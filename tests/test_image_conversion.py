"""이미지 변환, 실제 PDF 렌더링 및 혼합 병합 회귀 테스트."""
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader, PdfWriter

from pdf_helper import service
from pdf_helper.image_conversion import A4_WIDTH, A4_HEIGHT, a4_layout, convert_image_to_pdf
from pdf_helper.merge_control import MergeCancelled, MergeControl
from pdf_helper.preview import render_image_page, render_pdf_page


def make_image(path, size=(100, 200), color="red"):
    with Image.new("RGB", size, color) as image:
        image.save(path)


def pixel(render, x, y):
    offset = y * render.stride + x * 3
    return tuple(render.pixels[offset:offset + 3])


@pytest.mark.parametrize("suffix,size", [(".png", (100, 200)), (".JPG", (200, 100)), (".jpeg", (100, 100))])
def test_image_to_a4_and_preview(tmp_path, suffix, size):
    source = tmp_path / ("한글 이미지" + suffix)
    make_image(source, size)
    original = source.read_bytes()
    pdf = convert_image_to_pdf(source, tmp_path / "work")
    reader = PdfReader(pdf)
    page = reader.pages[0]
    expected = (A4_HEIGHT, A4_WIDTH) if size[0] > size[1] else (A4_WIDTH, A4_HEIGHT)
    assert len(reader.pages) == 1
    assert float(page.mediabox.width) == pytest.approx(expected[0], abs=0.001)
    assert float(page.mediabox.height) == pytest.approx(expected[1], abs=0.001)
    assert source.read_bytes() == original
    preview = render_image_page(source)
    assert preview.image_size == size and preview.page_count == 1
    assert max(preview.width, preview.height) <= 1800
    rendered = render_pdf_page(pdf)
    for view in (preview, rendered):
        r, g, b = pixel(view, view.width // 2, view.height // 2)
        assert r > 240 and g < 20 and b < 20
        assert min(pixel(view, 2, 2)) > 240


def test_png_transparency_and_lossless_rgb(tmp_path):
    source = tmp_path / "transparent.png"
    with Image.new("RGBA", (100, 200), (0, 0, 0, 0)) as image:
        image.paste((15, 90, 180, 255), (20, 70, 80, 130))
        image.save(source)
    result = convert_image_to_pdf(source, tmp_path / "work")
    image = PdfReader(result).pages[0].images[0].image
    assert image.getpixel((0, 0)) == (255, 255, 255)
    assert image.getpixel((50, 100)) == (15, 90, 180)
    assert image.size == (100, 200)


def test_jpeg_exif_rotation_applies_to_pdf_and_preview(tmp_path):
    source = tmp_path / "rotate.jpg"
    with Image.new("RGB", (200, 100), "red") as image:
        image.paste("blue", (0, 0, 100, 100))
        exif = image.getexif()
        exif[274] = 6
        image.save(source, exif=exif, quality=95)
    preview = render_image_page(source)
    assert preview.image_size == (100, 200)
    pdf = convert_image_to_pdf(source, tmp_path / "work")
    rendered = render_pdf_page(pdf)
    for view in (preview, rendered):
        assert view.height > view.width
        top = pixel(view, view.width // 2, view.height // 4)
        bottom = pixel(view, view.width // 2, view.height * 3 // 4)
        assert top[2] > 200 and top[0] < 30
        assert bottom[0] > 200 and bottom[2] < 30


def test_layout_preserves_ratio():
    page_w, page_h, draw_w, draw_h, x, y = a4_layout(300, 100)
    assert draw_w / draw_h == pytest.approx(3)
    assert draw_w + 2*x == pytest.approx(page_w)
    assert draw_h + 2*y == pytest.approx(page_h)


@pytest.mark.parametrize("kind", ["corrupt", "wrong_extension", "animated", "oversized"])
def test_bad_image_preserves_existing_result(tmp_path, monkeypatch, kind):
    source = tmp_path / "bad.png"
    if kind == "corrupt":
        source.write_bytes(b"invalid")
    elif kind == "wrong_extension":
        with Image.new("RGB", (30, 30)) as image:
            image.save(source, format="JPEG")
    elif kind == "animated":
        with Image.new("RGB", (30, 30), "red") as first, Image.new("RGB", (30, 30), "blue") as second:
            first.save(source, save_all=True, append_images=[second], duration=100, loop=0)
    else:
        make_image(source, (30, 30))
        monkeypatch.setattr("pdf_helper.image_conversion.MAX_SOURCE_PIXELS", 100)
    output = tmp_path / "out.pdf"
    output.write_bytes(b"old result")
    with pytest.raises(ValueError):
        service.merge_documents([source], output)
    assert output.read_bytes() == b"old result"
    assert not list(tmp_path.glob(".pdf-helper-*.pdf"))


def test_mixed_documents_and_images_encrypted(tmp_path, monkeypatch):
    png = tmp_path / "a.png"
    jpg = tmp_path / "b.jpg"
    pdf = tmp_path / "locked.pdf"
    word = tmp_path / "file.docx"
    converted = tmp_path / "word.pdf"
    output = tmp_path / "out.pdf"
    make_image(png, (100, 200))
    make_image(jpg, (200, 100))
    word.write_bytes(b"mock")
    for path, width, password in ((pdf, 111, "old"), (converted, 222, None)):
        writer = PdfWriter()
        writer.add_blank_page(width=width, height=300)
        if password:
            writer.encrypt(password, algorithm="AES-256")
        with path.open("wb") as stream:
            writer.write(stream)
        writer.close()
    monkeypatch.setattr(service, "convert_word_to_pdf", lambda *args, **kwargs: converted)
    events = []
    assert service.merge_documents(
        [png, pdf, word, jpg], output, "new", known_passwords=("old",),
        report_progress=events.append, control=MergeControl(),
    ) == 4
    reader = PdfReader(output)
    assert reader.decrypt("new")
    assert [float(p.mediabox.width) for p in reader.pages] == pytest.approx([A4_WIDTH, 111, 222, A4_HEIGHT])
    assert [e.index for e in events if e.phase == "converting_image"] == [0, 3]
    assert [e.pages for e in events if e.phase == "file_done"] == [1, 2, 3, 4]


def test_image_only_without_libreoffice_and_cancel(tmp_path, monkeypatch):
    source = tmp_path / "image.png"
    make_image(source)
    output = tmp_path / "out.pdf"
    monkeypatch.setattr(service, "find_libreoffice", lambda: pytest.fail("LibreOffice 불필요"))
    assert service.merge_documents([source], output) == 1
    old = output.read_bytes()
    control = MergeControl()

    def progress(event):
        if event.phase == "converting_image":
            control.request_cancel()

    with pytest.raises(MergeCancelled):
        service.merge_documents([source], output, control=control, report_progress=progress)
    assert output.read_bytes() == old


def test_cancel_after_decode_preserves_output(tmp_path, monkeypatch):
    from pdf_helper import image_conversion
    source = tmp_path / "image.png"
    make_image(source)
    output = tmp_path / "out.pdf"
    output.write_bytes(b"old")
    control = MergeControl()
    real_open = image_conversion.open_image
    from contextlib import contextmanager

    @contextmanager
    def open_and_cancel(*args, **kwargs):
        with real_open(*args, **kwargs) as result:
            control.request_cancel()
            yield result

    monkeypatch.setattr(image_conversion, "open_image", open_and_cancel)
    with pytest.raises(MergeCancelled):
        service.merge_documents([source], output, control=control)
    assert output.read_bytes() == b"old"
