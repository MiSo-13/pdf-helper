"""PDF 결과 부가 기능과 기존 병합/취소의 통합 회귀 테스트."""
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import DecodedStreamObject, NameObject, RectangleObject

from pdf_helper import service
from pdf_helper.merge_control import MergeControl, MergeCancelled
from pdf_helper.page_plan import PagePlan, file_signature
from pdf_helper.pdf_utilities import PdfOptions, split_destination
from pdf_helper.preview import render_pdf_page


def make_pdf(path, widths, *, password=None, rotations=None, large=False):
    writer = PdfWriter()
    try:
        for i, width in enumerate(widths):
            page = writer.add_blank_page(width=width, height=400)
            if rotations:
                page.rotate(rotations[i])
            if large:
                stream = DecodedStreamObject()
                stream.set_data(b"q 0 0 0 rg 10 10 30 30 re f Q\n" * 5000)
                page[NameObject("/Contents")] = writer._add_object(stream)
        if password:
            writer.encrypt(password, algorithm="AES-256")
        with path.open("wb") as stream:
            writer.write(stream)
    finally:
        writer.close()


def test_compression_reduces_repetitive_stream_without_pixel_changes(tmp_path):
    source = tmp_path / "source.pdf"
    plain = tmp_path / "plain.pdf"
    compressed = tmp_path / "compressed.pdf"
    make_pdf(source, [300, 300], large=True)
    original = source.read_bytes()
    service.merge_documents([source], plain)
    service.merge_documents([source], compressed, options=PdfOptions(compress=True))
    assert compressed.stat().st_size < plain.stat().st_size
    assert len(PdfReader(compressed).pages) == 2
    assert render_pdf_page(plain).pixels == render_pdf_page(compressed).pixels
    assert source.read_bytes() == original


def test_bookmarks_follow_file_order_and_selected_pages(tmp_path):
    first = tmp_path / "한글.pdf"
    second = tmp_path / "second.pdf"
    output = tmp_path / "merged.pdf"
    make_pdf(first, [101, 102, 103])
    make_pdf(second, [201, 202], password="old")
    plan = PagePlan.original(3, file_signature(first)).select_range("3,1")
    assert service.merge_documents(
        [first, second], output, "new", known_passwords=("old",),
        page_plans={first: plan}, options=PdfOptions(bookmarks=True, page_numbers=True, compress=True),
    ) == 4
    reader = PdfReader(output)
    assert reader.decrypt("new")
    assert [int(p.mediabox.width) for p in reader.pages] == [103, 101, 201, 202]
    assert [item.title for item in reader.outline] == ["한글", "second"]
    assert [reader.get_destination_page_number(item) for item in reader.outline] == [0, 2]
    assert all(f"{i} / 4" in p.extract_text() for i, p in enumerate(reader.pages, 1))


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_number_is_visible_at_bottom_for_rotated_and_cropped_pages(tmp_path, rotation):
    source = tmp_path / "source.pdf"
    output = tmp_path / "numbered.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(width=360, height=480)
    page.cropbox = RectangleObject((30, 40, 330, 440))
    page.rotate(rotation)
    with source.open("wb") as stream:
        writer.write(stream)
    writer.close()
    service.merge_documents([source], output, options=PdfOptions(page_numbers=True))
    reader = PdfReader(output)
    assert reader.pages[0].rotation == rotation
    assert tuple(reader.pages[0].cropbox) == (30, 40, 330, 440)
    assert "1 / 1" in reader.pages[0].extract_text()
    image = render_pdf_page(output)
    dark = []
    for y in range(image.height):
        for x in range(image.width):
            pos = y * image.stride + x * 3
            if max(image.pixels[pos:pos+3]) < 100:
                dark.append((x, y))
    assert dark
    assert min(y for x, y in dark) > image.height * 0.8
    assert abs(sum(x for x, y in dark) / len(dark) - image.width / 2) < image.width * 0.1


def test_split_preserves_order_global_numbering_and_password(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "result.pdf"
    make_pdf(source, [101, 102, 103, 104, 105])
    output.write_bytes(b"existing single PDF is untouched")
    control = MergeControl()
    events = []
    assert service.merge_documents(
        [source], output, "new", options=PdfOptions(split_every=2, page_numbers=True, compress=True),
        control=control, report_progress=events.append,
    ) == 5
    assert output.read_bytes() == b"existing single PDF is untouched"
    parts = sorted(split_destination(output).glob("*.pdf"))
    assert [p.name for p in parts] == ["part_0001.pdf", "part_0002.pdf", "part_0003.pdf"]
    widths = []
    numbers = []
    counts = []
    for part in parts:
        reader = PdfReader(part)
        assert reader.is_encrypted and reader.decrypt("new")
        counts.append(len(reader.pages))
        for page in reader.pages:
            widths.append(int(page.mediabox.width))
            numbers.append(page.extract_text().strip())
    assert counts == [2, 2, 1]
    assert widths == [101, 102, 103, 104, 105]
    assert numbers == [f"{i} / 5" for i in range(1, 6)]
    assert [e.phase for e in events][-3:] == ["splitting", "committing", "done"]
    assert not control.request_cancel()
    assert not list(tmp_path.glob(".pdf-helper-split-*"))


def test_split_never_replaces_existing_folder(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "result.pdf"
    make_pdf(source, [100])
    folder = split_destination(output)
    folder.mkdir()
    existing = folder / "part_0001.pdf"
    existing.write_bytes(b"previous")
    with pytest.raises(FileExistsError):
        service.merge_documents([source], output, options=PdfOptions(split_every=1))
    assert existing.read_bytes() == b"previous"


@pytest.mark.parametrize("phase,options", [
    ("numbering", PdfOptions(page_numbers=True)),
    ("compressing", PdfOptions(compress=True)),
    ("splitting", PdfOptions(split_every=1)),
])
def test_utility_phase_cancel_preserves_existing_output(tmp_path, phase, options):
    source = tmp_path / "source.pdf"
    output = tmp_path / "result.pdf"
    make_pdf(source, [100, 200])
    output.write_bytes(b"old")
    control = MergeControl()
    def progress(event):
        if event.phase == phase:
            control.request_cancel()
    with pytest.raises(MergeCancelled):
        service.merge_documents([source], output, options=options, control=control, report_progress=progress)
    assert output.read_bytes() == b"old"
    assert not split_destination(output).exists()
    assert not list(tmp_path.glob(".pdf-helper*"))


def test_cancel_during_split_write_does_not_publish_partial_folder(tmp_path, monkeypatch):
    source = tmp_path / "source.pdf"
    output = tmp_path / "result.pdf"
    make_pdf(source, [100, 200, 300])
    control = MergeControl()
    real_write = PdfWriter.write
    calls = 0
    def cancel_after_first_part(self, stream):
        nonlocal calls
        calls += 1
        result = real_write(self, stream)
        if calls == 2:
            control.request_cancel()
        return result
    monkeypatch.setattr(PdfWriter, "write", cancel_after_first_part)
    with pytest.raises(MergeCancelled):
        service.merge_documents([source], output, options=PdfOptions(split_every=1), control=control)
    assert calls == 2
    assert not split_destination(output).exists()
    assert not list(tmp_path.glob(".pdf-helper-split-*"))


@pytest.mark.parametrize("value", [-1, 100001, 1.5, True])
def test_invalid_split_options(value):
    with pytest.raises(ValueError):
        PdfOptions(split_every=value)
