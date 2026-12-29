"""페이지 범위, 편집 계획 및 실제 PDF 출력 회귀 테스트."""
import os

import pytest
from pypdf import PdfReader, PdfWriter

from pdf_helper import service
from pdf_helper.page_plan import PageEdit, PagePlan, file_signature, parse_page_range


def make_pdf(path, widths, password=None, rotate_first=0):
    writer = PdfWriter()
    try:
        for i, width in enumerate(widths):
            page = writer.add_blank_page(width=width, height=400)
            if i == 0 and rotate_first:
                page.rotate(rotate_first)
        if password is not None:
            writer.encrypt(password, algorithm="AES-256")
        with path.open("wb") as stream:
            writer.write(stream)
    finally:
        writer.close()


def test_parse_range_preserves_order_and_descending():
    assert parse_page_range(" 3-1, 5, 7-8 ", 8) == (2, 1, 0, 4, 6, 7)


@pytest.mark.parametrize("text", ["", "0", "4", "1,1", "1-3,2", "1,", "-1", "a", "2--3"])
def test_invalid_ranges_are_rejected(text):
    with pytest.raises(ValueError):
        parse_page_range(text, 3)


def test_plan_operations_and_serialization():
    original = PagePlan.original(5, (100, 1700000000000000000))
    plan = original.select_range("5, 2-3").rotate([0, 2], 90)
    plan = plan.move(2, -1).delete([2])
    assert plan.pages == (PageEdit(4, 90), PageEdit(2, 90))
    assert plan.select_range("3, 1").pages == (PageEdit(2, 90), PageEdit(0))
    assert plan.rotate([0], -90).pages[0].rotation == 0
    assert PagePlan.from_data(plan.to_data()) == plan
    assert original.is_original and not plan.is_original
    with pytest.raises(ValueError, match="최소 한 페이지"):
        plan.delete([0, 1])
    with pytest.raises(ValueError):
        PagePlan(2, (1, 2), (PageEdit(2),))
    with pytest.raises(ValueError):
        PagePlan(2, (1, 2), (PageEdit(0), PageEdit(0)))
    with pytest.raises(ValueError):
        PageEdit(0, 45)


def test_selected_pages_mixed_inputs_and_encryption(tmp_path, monkeypatch):
    first = tmp_path / "first.pdf"
    locked = tmp_path / "locked.pdf"
    word = tmp_path / "attachment.docx"
    converted = tmp_path / "converted.pdf"
    output = tmp_path / "merged.pdf"
    make_pdf(first, [100, 200, 300], rotate_first=90)
    make_pdf(locked, [500, 600, 700], "old-secret")
    make_pdf(converted, [900])
    word.write_text("mock Word")
    originals = {path: path.read_bytes() for path in (first, locked, word)}
    monkeypatch.setattr(service, "convert_word_to_pdf", lambda *args: converted)
    plan_a = PagePlan.original(3, file_signature(first)).select_range("3,1").rotate([0, 1], 90)
    plan_b = PagePlan.original(3, file_signature(locked)).select_range("2").rotate([0], -90)

    assert service.merge_documents(
        [first, word, locked], output, "new-secret",
        known_passwords=("old-secret",),
        page_plans={first: plan_a, str(locked): plan_b},
        request_password=lambda *args: pytest.fail("기존 암호를 재사용해야 합니다."),
    ) == 4
    reader = PdfReader(output)
    assert not reader.decrypt("old-secret")
    assert reader.decrypt("new-secret")
    assert [int(p.mediabox.width) for p in reader.pages] == [300, 100, 900, 600]
    assert [p.rotation for p in reader.pages] == [90, 180, 0, 270]
    assert all(path.read_bytes() == data for path, data in originals.items())


def test_changed_source_preserves_existing_output(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "existing.pdf"
    make_pdf(source, [100, 200])
    plan = PagePlan.original(2, file_signature(source)).select_range("2")
    output.write_bytes(b"previous result")
    old = source.stat()
    os.utime(source, ns=(old.st_atime_ns, old.st_mtime_ns + 2_000_000_000))
    with pytest.raises(ValueError, match="원본 PDF가 변경"):
        service.merge_documents([source], output, page_plans={source: plan})
    assert output.read_bytes() == b"previous result"


def test_page_count_mismatch_preserves_existing_output(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "existing.pdf"
    make_pdf(source, [100, 200])
    plan = PagePlan.original(3, file_signature(source)).select_range("1")
    output.write_bytes(b"previous result")
    with pytest.raises(ValueError, match="원본 PDF가 변경"):
        service.merge_documents([source], output, page_plans={source: plan})
    assert output.read_bytes() == b"previous result"


def test_plan_for_word_or_unlisted_source_rejected(tmp_path):
    source = tmp_path / "source.pdf"
    word = tmp_path / "file.docx"
    output = tmp_path / "merged.pdf"
    make_pdf(source, [100, 200])
    word.write_text("mock")
    plan = PagePlan.original(2, file_signature(source)).select_range("1")
    with pytest.raises(ValueError, match="PDF에만"):
        service.merge_documents([word], output, page_plans={word: plan})
    with pytest.raises(ValueError, match="PDF에만"):
        service.merge_documents([word], output, page_plans={source: plan})
    assert not output.exists()
