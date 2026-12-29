"""PDF 단일 페이지 렌더링 및 암호 보호 회귀 테스트."""
import pytest
from pypdf import PdfReader, PdfWriter

from pdf_helper.preview import MAX_EDGE, PreviewPasswordRequired, format_file_size, render_pdf_page
from pdf_helper.service import merge_documents


def make_pdf(path, password=None):
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=400)
    writer.add_blank_page(width=600, height=300)
    if password is not None:
        writer.encrypt(password, algorithm="AES-256")
    with path.open("wb") as handle:
        writer.write(handle)
    writer.close()


def test_render_single_page_with_owned_pixels(tmp_path):
    path = tmp_path / "한글 문서.pdf"
    make_pdf(path)
    first = render_pdf_page(path)
    second = render_pdf_page(path, 1)
    assert first.page_index == 0 and second.page_index == 1
    assert first.page_count == second.page_count == 2
    assert first.width < first.height and second.width > second.height
    assert first.stride >= first.width * 3
    assert len(first.pixels) == first.stride * first.height
    assert first.pixels[:3] == b"\xff\xff\xff"
    assert first.size_bytes == path.stat().st_size
    # PDFium 파일 핸들이 닫혔는지 Windows에서도 확인한다.
    path.unlink()


def test_render_large_page_is_bounded(tmp_path):
    path = tmp_path / "large.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=20000, height=20000)
    with path.open("wb") as handle:
        writer.write(handle)
    writer.close()
    result = render_pdf_page(path)
    assert max(result.width, result.height) <= MAX_EDGE + 1
    assert result.width * result.height <= 3_010_000


def test_preview_password_and_merge_reuse(tmp_path):
    source = tmp_path / "locked.pdf"
    output = tmp_path / "merged.pdf"
    make_pdf(source, "old-secret")
    original = source.read_bytes()
    with pytest.raises(PreviewPasswordRequired):
        render_pdf_page(source)
    with pytest.raises(PreviewPasswordRequired):
        render_pdf_page(source, password="incorrect")
    assert render_pdf_page(source, password="old-secret").page_count == 2

    def unexpected_prompt(*args):
        pytest.fail("미리보기에서 확인한 암호를 재사용해야 합니다.")

    assert merge_documents(
        [source], output, "new-secret", known_passwords=("old-secret",),
        request_password=unexpected_prompt,
    ) == 2
    reader = PdfReader(output)
    assert reader.decrypt("new-secret")
    assert source.read_bytes() == original


def test_preview_invalid_document_or_page(tmp_path):
    path = tmp_path / "one.pdf"
    make_pdf(path)
    with pytest.raises(ValueError, match="페이지 범위"):
        render_pdf_page(path, 2)
    path.write_bytes(b"invalid")
    with pytest.raises(Exception) as exc:
        render_pdf_page(path)
    assert not isinstance(exc.value, PreviewPasswordRequired)


def test_format_file_size():
    assert format_file_size(0) == "0 B"
    assert format_file_size(1536) == "1.5 KB"
    assert format_file_size(1024 ** 2) == "1.0 MB"
