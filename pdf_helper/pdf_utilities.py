"""PDF 결과 후처리 및 분할 저장. 원본 파일은 변경하지 않는다."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable
import os
from inspect import signature
import tempfile
import shutil

from pypdf import PdfReader, PdfWriter, PageObject
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject

from .merge_control import MergeControl
from .output_publish import publish_directory


@dataclass(frozen=True)
class PdfOptions:
    compress: bool = False
    bookmarks: bool = False
    page_numbers: bool = False
    split_every: int = 0

    def __post_init__(self):
        if type(self.split_every) is not int or not 0 <= self.split_every <= 100000:
            raise ValueError("분할 페이지 수는 0~100000 사이여야 합니다.")


def split_destination(output: str | Path) -> Path:
    path = Path(output).expanduser().resolve()
    return path.with_name(path.stem + "_split")


def add_page_number(page: PageObject, number: int, total: int) -> None:
    """회전된 CropBox의 보이는 하단 중앙에 ASCII 페이지 번호를 추가한다."""
    box = page.cropbox
    x, y = float(box.left), float(box.bottom)
    w, h = float(box.width), float(box.height)
    rotation = page.rotation % 360
    if w <= 0 or h <= 0 or rotation not in (0, 90, 180, 270):
        raise ValueError("페이지 번호를 추가할 수 없는 페이지 크기 또는 회전입니다.")
    vw, vh = (h, w) if rotation in (90, 270) else (w, h)
    label = f"{number} / {total}"
    font_size = min(10, vw / (len(label) + 4), vh / 12)
    # Helvetica의 숫자와 슬래시, 공백은 폭이 알려져 있다.
    text_width = sum(0.556 if char.isdigit() else 0.278 for char in label) * font_size
    tx = (vw - text_width) / 2
    ty = min(18.0, vh * 0.06)
    overlay = PageObject.create_blank_page(width=vw, height=vh)
    overlay[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({
            NameObject("/FNum"): DictionaryObject({
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }),
        }),
    })
    content = DecodedStreamObject()
    pad = font_size * 0.25
    content.set_data((
        f"q 1 g {tx-pad:.6f} {ty-pad:.6f} {text_width+2*pad:.6f} "
        f"{font_size+2*pad:.6f} re f 0 g BT /FNum {font_size:.6f} Tf "
        f"1 0 0 1 {tx:.6f} {ty:.6f} Tm ({label}) Tj ET Q"
    ).encode("ascii"))
    overlay[NameObject("/Contents")] = content
    ctm = {
        0: (1, 0, 0, 1, x, y),
        90: (0, 1, -1, 0, x+w, y),
        180: (-1, 0, 0, -1, x+w, y+h),
        270: (0, -1, 1, 0, x, y+h),
    }[rotation]
    page.merge_transformed_page(overlay, ctm, over=True, expand=False)


def optimize_pdf(writer: PdfWriter, checkpoint: Callable[[], None]) -> None:
    """이미지 해상도를 변경하지 않는 콘텐츠 스트림/중복 객체 최적화."""
    for page in writer.pages:
        checkpoint()
        page.compress_content_streams()
    checkpoint()
    # pypdf 5.x/초기 6.x와 최신 6.x의 이름 차이를 지원한다.
    compress = writer.compress_identical_objects
    if "remove_duplicates" in signature(compress).parameters:
        compress(remove_duplicates=True, remove_unreferenced=True)
    else:
        compress(remove_identicals=True, remove_orphans=True)
    checkpoint()


def save_split(writer: PdfWriter, output: Path, options: PdfOptions,
               password: str | None, control: MergeControl | None,
               progress: Callable[[str], None], checkpoint: Callable[[], None]) -> Path:
    """모든 분할 PDF를 임시 폴더에 작성하고 새 폴더로 공개한다."""
    destination = split_destination(output)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"분할 결과 폴더가 이미 있습니다: {destination}")
    total = len(writer.pages)
    stage = Path(tempfile.mkdtemp(prefix=".pdf-helper-split-", dir=destination.parent))
    try:
        # 중간 PDF는 접근이 제한된 임시 폴더에만 보관한다.
        with tempfile.TemporaryDirectory(prefix="pdf-helper-split-source-") as work:
            intermediate = Path(work) / "source.pdf"
            with intermediate.open("wb") as stream:
                writer.write(stream)
            checkpoint()
            reader = PdfReader(intermediate, strict=False)
            try:
                for part, start in enumerate(range(0, total, options.split_every), 1):
                    checkpoint()
                    end = min(total, start + options.split_every)
                    result = PdfWriter()
                    try:
                        result.append(reader, pages=(start, end))
                        if options.compress:
                            optimize_pdf(result, checkpoint)
                        if password is not None:
                            result.encrypt(user_password=password, algorithm="AES-256")
                        checkpoint()
                        with (stage / f"part_{part:04d}.pdf").open("wb") as stream:
                            result.write(stream)
                            stream.flush()
                            os.fsync(stream.fileno())
                        checkpoint()
                    finally:
                        result.close()
            finally:
                reader.close()
        checkpoint()
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(f"분할 결과 폴더가 이미 있습니다: {destination}")
        if control is not None:
            control.begin_commit()
        progress("committing")
        publish_directory(stage, destination)
        return destination
    finally:
        if stage.exists():
            shutil.rmtree(stage)
