"""PNG/JPEG 이미지의 방향 보정, 제한된 디코딩 및 A4 PDF 변환."""
from __future__ import annotations

from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import Iterator

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader, PdfWriter, Transformation
from pypdf.generic import (
    DecodedStreamObject, DictionaryObject, NameObject, NumberObject,
)

from .merge_control import MergeControl

IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg"})
MAX_SOURCE_PIXELS = 40_000_000
MAX_SOURCE_EDGE = 20_000
MAX_PDF_EDGE = 3508
A4_WIDTH = 595.275590551
A4_HEIGHT = 841.88976378


@contextmanager
def open_image(path: str | Path, max_edge: int = MAX_PDF_EDGE) -> Iterator[tuple[Image.Image, tuple[int, int]]]:
    """실제 포맷 및 크기를 검증하고 EXIF 방향을 적용한 RGB 이미지를 반환한다."""
    source = Path(path)
    if source.suffix.lower() not in IMAGE_SUFFIXES:
        raise ValueError(f"지원하지 않는 이미지 형식: {source.name}")
    try:
        with Image.open(source, formats=["PNG", "JPEG"]) as original:
            expected = "PNG" if source.suffix.lower() == ".png" else "JPEG"
            if original.format != expected:
                raise ValueError(f"이미지 확장자와 실제 형식이 다릅니다: {source.name}")
            width, height = original.size
            if (width <= 0 or height <= 0 or max(width, height) > MAX_SOURCE_EDGE
                    or width * height > MAX_SOURCE_PIXELS):
                raise ValueError(f"이미지 크기가 허용 범위를 초과했습니다: {source.name}")
            if getattr(original, "n_frames", 1) != 1:
                raise ValueError(f"여러 프레임 이미지(APNG)는 지원하지 않습니다: {source.name}")
            # 먼저 디코딩/축소하고 EXIF 방향을 보정해 큰 RGB/RGBA 복사본 수를 줄인다.
            orientation = original.getexif().get(274, 1)
            source_size = (height, width) if orientation in (5, 6, 7, 8) else (width, height)
            # 투명 팔레트 PNG는 RGBA로 변환해 리샘플링 시 투명도를 유지한다.
            if original.mode in ("P", "PA", "LA") or "transparency" in original.info:
                working = original.convert("RGBA")
            else:
                working = original
            try:
                working.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
                ImageOps.exif_transpose(working, in_place=True)
                if "A" in working.getbands():
                    with working.convert("RGBA") as rgba:
                        with rgba.getchannel("A") as alpha:
                            rgb = Image.new("RGB", rgba.size, "white")
                            rgb.paste(rgba, mask=alpha)
                else:
                    rgb = working.convert("RGB")
                try:
                    yield rgb, source_size
                finally:
                    rgb.close()
            finally:
                if working is not original:
                    working.close()
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValueError(f"이미지를 읽을 수 없습니다: {source.name}") from exc


def a4_layout(width: int, height: int) -> tuple[float, float, float, float, float, float]:
    """자동 방향 A4 안에 비율 유지 및 중앙 배치 (잘림/늘어남 없음)."""
    page_w, page_h = (A4_HEIGHT, A4_WIDTH) if width > height else (A4_WIDTH, A4_HEIGHT)
    scale = min(page_w / width, page_h / height)
    draw_w, draw_h = width * scale, height * scale
    return page_w, page_h, draw_w, draw_h, (page_w - draw_w) / 2, (page_h - draw_h) / 2


def convert_image_to_pdf(source: Path, work_dir: Path, *,
                         control: MergeControl | None = None) -> Path:
    """이미지 하나를 A4 한 페이지로 변환한다. PNG는 RGB 무손실 압축을 사용한다."""
    def checkpoint():
        if control is not None:
            control.checkpoint()

    checkpoint()
    source = Path(source)
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    output = work_dir / "image.pdf"
    with open_image(source) as (rgb, source_size):
        checkpoint()
        page_w, page_h, draw_w, draw_h, x, y = a4_layout(*source_size)
        writer = PdfWriter()
        try:
            if source.suffix.lower() == ".png":
                # PNG의 텍스트/선명한 경계를 JPEG로 재압축하지 않는다.
                page = writer.add_blank_page(width=page_w, height=page_h)
                image = DecodedStreamObject()
                image.set_data(rgb.tobytes())
                image.update({
                    NameObject("/Type"): NameObject("/XObject"),
                    NameObject("/Subtype"): NameObject("/Image"),
                    NameObject("/Width"): NumberObject(rgb.width),
                    NameObject("/Height"): NumberObject(rgb.height),
                    NameObject("/ColorSpace"): NameObject("/DeviceRGB"),
                    NameObject("/BitsPerComponent"): NumberObject(8),
                })
                image = image.flate_encode()
                image_ref = writer._add_object(image)
                page[NameObject("/Resources")] = DictionaryObject({
                    NameObject("/XObject"): DictionaryObject({NameObject("/Im0"): image_ref}),
                })
                content = DecodedStreamObject()
                content.set_data(
                    f"q {draw_w:.6f} 0 0 {draw_h:.6f} {x:.6f} {y:.6f} cm /Im0 Do Q".encode("ascii")
                )
                page[NameObject("/Contents")] = writer._add_object(content)
                checkpoint()
                with output.open("wb") as stream:
                    writer.write(stream)
            else:
                # Pillow JPEG PDF를 메모리에서 만든 후 A4 페이지에 비율대로 배치한다.
                with BytesIO() as buffer:
                    rgb.save(buffer, format="PDF", resolution=72.0, quality=95, subsampling=0)
                    checkpoint()
                    buffer.seek(0)
                    reader = PdfReader(buffer)
                    page = writer.add_blank_page(width=page_w, height=page_h)
                    page.merge_transformed_page(
                        reader.pages[0],
                        Transformation().scale(draw_w / rgb.width, draw_h / rgb.height).translate(x, y),
                    )
                    with output.open("wb") as stream:
                        writer.write(stream)
            checkpoint()
        finally:
            writer.close()
    return output
