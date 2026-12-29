"""변환/병합/암호화 회귀 테스트."""
from pathlib import Path
import pytest
from pypdf import PdfReader, PdfWriter
from pdf_helper import service


def make_pdf(path: Path, count: int) -> None:
    writer = PdfWriter()
    for _ in range(count):
        writer.add_blank_page(width=300, height=400)
    with path.open("wb") as stream:
        writer.write(stream)


def test_password_is_random_and_valid():
    a, b = service.generate_password(), service.generate_password()
    assert len(a) == len(b) == 16
    assert a != b
    assert all(char in service.PASSWORD_ALPHABET for char in a)
    with pytest.raises(ValueError):
        service.generate_password(11)


@pytest.mark.parametrize("password", [None, "strong-password-123!"])
def test_pdf_merge_preserves_order_and_encryption(tmp_path, monkeypatch, password):
    original = tmp_path / "original.pdf"
    converted = tmp_path / "converted.pdf"
    word = tmp_path / "attachment.docx"
    result = tmp_path / "result.pdf"
    make_pdf(original, 2)
    make_pdf(converted, 3)
    word.write_bytes(b"fake docx - conversion is mocked")
    monkeypatch.setattr(service, "convert_word_to_pdf", lambda path, directory: converted)

    assert service.create_merged_pdf(original, word, result, password) == 5
    reader = PdfReader(result)
    assert reader.is_encrypted == (password is not None)
    if password:
        assert reader.decrypt("incorrect") == 0
        assert reader.decrypt(password) != 0
    assert len(reader.pages) == 5


def test_failed_conversion_does_not_replace_existing_result(tmp_path, monkeypatch):
    original = tmp_path / "original.pdf"
    word = tmp_path / "file.docx"
    output = tmp_path / "existing.pdf"
    make_pdf(original, 1)
    word.write_text("mock")
    output.write_bytes(b"do not modify")
    def fail(*args):
        raise RuntimeError("conversion error")
    monkeypatch.setattr(service, "convert_word_to_pdf", fail)
    with pytest.raises(RuntimeError, match="conversion error"):
        service.create_merged_pdf(original, word, output)
    assert output.read_bytes() == b"do not modify"


def test_output_cannot_overwrite_input(tmp_path):
    original = tmp_path / "original.pdf"
    word = tmp_path / "file.docx"
    make_pdf(original, 1)
    word.write_text("mock")
    with pytest.raises(ValueError, match="다른 경로"):
        service.create_merged_pdf(original, word, original)


def test_convert_rejects_unknown_extension(tmp_path):
    unknown = tmp_path / "file.txt"
    unknown.write_text("hello")
    with pytest.raises(ValueError, match="docx"):
        service.convert_word_to_pdf(unknown, tmp_path)


def test_convert_command_and_result(tmp_path, monkeypatch):
    word = tmp_path / "attachment.docx"
    word.write_text("mock")
    monkeypatch.setattr(service, "find_libreoffice", lambda: "/usr/bin/soffice")

    class Completed:
        returncode = 0
        stderr = ""
        stdout = ""

    def fake_run(cmd, **kwargs):
        assert "--headless" in cmd
        assert "--convert-to" in cmd
        assert kwargs["timeout"] == 120
        output = Path(cmd[cmd.index("--outdir") + 1])
        (output / "attachment.pdf").write_bytes(b"mock pdf")
        return Completed()

    monkeypatch.setattr(service.subprocess, "run", fake_run)
    assert service.convert_word_to_pdf(word, tmp_path).name == "attachment.pdf"


def test_merge_uses_tolerant_pdf_reader(tmp_path, monkeypatch):
    original = tmp_path / "input.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(original, 1)
    real_reader = service.PdfReader
    strict_values = []

    def tracking_reader(*args, **kwargs):
        strict_values.append(kwargs.get("strict"))
        return real_reader(*args, **kwargs)

    monkeypatch.setattr(service, "PdfReader", tracking_reader)
    assert service.merge_documents([original], output) == 1
    assert strict_values == [False]
    assert len(real_reader(output).pages) == 1


def make_encrypted_pdf(path: Path, width: int, password: str) -> None:
    writer = PdfWriter()
    try:
        writer.add_blank_page(width=width, height=300)
        writer.encrypt(user_password=password, owner_password="owner-only-secret", algorithm="AES-256")
        with path.open("wb") as stream:
            writer.write(stream)
    finally:
        writer.close()


def test_empty_user_password_merges_without_prompt(tmp_path):
    protected = tmp_path / "restricted.pdf"
    output = tmp_path / "result.pdf"
    make_encrypted_pdf(protected, 111, "")
    original = protected.read_bytes()
    statuses = []

    def unexpected_prompt(*args):
        pytest.fail("열람 암호가 없는 PDF는 입력창을 표시하지 않아야 합니다.")

    assert service.merge_documents(
        [protected], output, "new-secret", request_password=unexpected_prompt,
        report_status=lambda path, status: statuses.append((path, status)),
    ) == 1
    reader = PdfReader(output)
    assert reader.is_encrypted
    assert not reader.decrypt("")
    assert reader.decrypt("new-secret")
    assert int(reader.pages[0].mediabox.width) == 111
    assert protected.read_bytes() == original
    assert statuses == [(protected.resolve(), "열람 암호 없음 (암호화)")]


def test_merge_encrypted_documents_retry_reuse_and_new_password(tmp_path):
    plain = tmp_path / "plain.pdf"
    make_pdf(plain, 1)
    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    third = tmp_path / "third.pdf"
    make_encrypted_pdf(first, 111, "shared-secret")
    make_encrypted_pdf(second, 222, "shared-secret")
    make_encrypted_pdf(third, 333, "different-secret")
    output = tmp_path / "result.pdf"
    originals = {p: p.read_bytes() for p in (first, second, third)}
    requests = []
    answers = iter(["wrong", "shared-secret", "different-secret"])

    def request(path, retry):
        requests.append((path.name, retry))
        return next(answers)

    assert service.merge_documents(
        [first, plain, second, third], output, "new-secret", request_password=request
    ) == 4
    assert requests == [("first.pdf", False), ("first.pdf", True), ("third.pdf", False)]
    reader = PdfReader(output)
    assert not reader.decrypt("shared-secret")
    assert not reader.decrypt("different-secret")
    assert reader.decrypt("new-secret")
    assert [int(p.mediabox.width) for p in reader.pages] == [111, 300, 222, 333]
    assert all(p.read_bytes() == data for p, data in originals.items())


def test_decrypted_merge_without_output_password(tmp_path):
    source = tmp_path / "protected.pdf"
    output = tmp_path / "plain.pdf"
    make_encrypted_pdf(source, 111, "old-secret")
    assert service.merge_documents(
        [source], output, request_password=lambda path, retry: "old-secret"
    ) == 1
    assert not PdfReader(output).is_encrypted

    # 이전 병합에서 입력한 암호를 새 작업에 보존하지 않는다.
    with pytest.raises(ValueError, match="열람 비밀번호가 필요"):
        service.merge_documents([source], output)
    assert not PdfReader(output).is_encrypted


@pytest.mark.parametrize("existing", [False, True])
def test_password_cancel_preserves_output(tmp_path, existing):
    plain = tmp_path / "plain.pdf"
    make_pdf(plain, 1)
    source = tmp_path / "protected.pdf"
    make_encrypted_pdf(source, 111, "old-secret")
    output = tmp_path / "result.pdf"
    if existing:
        output.write_bytes(b"keep existing result")
    answers = iter(["wrong", None])

    with pytest.raises(service.MergeCancelled):
        service.merge_documents(
            [plain, source], output, "new-secret",
            request_password=lambda path, retry: next(answers),
        )
    if existing:
        assert output.read_bytes() == b"keep existing result"
    else:
        assert not output.exists()
    assert not list(tmp_path.glob(".pdf-helper-*.pdf"))


def test_missing_password_does_not_overwrite_output(tmp_path):
    source = tmp_path / "protected.pdf"
    output = tmp_path / "result.pdf"
    make_encrypted_pdf(source, 111, "old-secret")
    output.write_bytes(b"keep existing result")
    with pytest.raises(ValueError, match="열람 비밀번호가 필요"):
        service.merge_documents([source], output)
    assert output.read_bytes() == b"keep existing result"
