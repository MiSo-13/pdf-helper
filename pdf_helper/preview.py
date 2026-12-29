"""PDFium을 이용한 제한된 크기의 단일 페이지 렌더링."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from threading import Lock
import math

# PDFium 호출은 서로 다른 문서를 처리하더라도 동시에 실행하지 않는다.
_PDFIUM_LOCK = Lock()
MAX_EDGE = 1800
MAX_PIXELS = 3_000_000


class PreviewPasswordRequired(Exception):
    """열람 암호가 없거나 올바르지 않다."""


@dataclass(frozen=True)
class PreviewPage:
    page_index: int
    page_count: int
    width: int
    height: int
    stride: int
    pixels: bytes = field(repr=False)
    size_bytes: int = 0
    image_size: tuple[int, int] | None = None


def format_file_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return ""


def render_pdf_page(path: str | Path, page_index: int = 0,
                    password: str | None = None) -> PreviewPage:
    """페이지 한 장만 렌더링한다. 파일 핸들과 비트맵을 작업 종료 전에 해제한다."""
    # 패키지 또는 네이티브 라이브러리가 없더라도 기존 병합은 실행 가능하다.
    import pypdfium2 as pdfium

    source = Path(path)
    with _PDFIUM_LOCK:
        try:
            document = pdfium.PdfDocument(source, password=password)
        except pdfium.PdfiumError as exc:
            if exc.err_code == pdfium.raw.FPDF_ERR_PASSWORD:
                raise PreviewPasswordRequired("PDF 열람 비밀번호가 필요합니다.") from None
            raise
        try:
            count = len(document)
            if not 0 <= page_index < count:
                raise ValueError("미리보기 페이지 범위가 올바르지 않습니다.")
            page = document[page_index]
            try:
                width, height = page.get_size()
                if not all(math.isfinite(v) and v > 0 for v in (width, height)):
                    raise ValueError("PDF 페이지 크기가 올바르지 않습니다.")
                scale = min(2.0, MAX_EDGE / max(width, height),
                            math.sqrt(MAX_PIXELS / width / height))
                if scale <= 0:
                    raise ValueError("PDF 페이지 크기가 너무 큽니다.")
                bitmap = page.render(
                    scale=scale, force_bitmap_format=pdfium.raw.FPDFBitmap_BGR,
                    rev_byteorder=True,
                )
                try:
                    return PreviewPage(page_index, count, bitmap.width, bitmap.height,
                                       bitmap.stride, bytes(bitmap.buffer), source.stat().st_size)
                finally:
                    bitmap.close()
            finally:
                page.close()
        finally:
            document.close()


def render_image_page(path: str | Path) -> PreviewPage:
    """이미지의 A4 배치 결과를 기존 미리보기 크기 제한 안에서 표시한다."""
    from PIL import Image
    from .image_conversion import a4_layout, open_image

    source = Path(path)
    with open_image(source, max_edge=MAX_EDGE) as (rgb, original_size):
        page_w, page_h, draw_w, draw_h, _, _ = a4_layout(*original_size)
        scale = min(MAX_EDGE / max(page_w, page_h),
                    math.sqrt(MAX_PIXELS / page_w / page_h))
        width, height = round(page_w * scale), round(page_h * scale)
        draw_size = (max(1, round(draw_w * scale)), max(1, round(draw_h * scale)))
        with rgb.resize(draw_size, Image.Resampling.LANCZOS) as resized:
            with Image.new("RGB", (width, height), "white") as canvas:
                canvas.paste(resized, ((width - resized.width) // 2,
                                      (height - resized.height) // 2))
                return PreviewPage(0, 1, width, height, width * 3, canvas.tobytes(),
                                   source.stat().st_size, original_size)
