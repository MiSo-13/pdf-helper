"""릴리즈 안정화: 파일 공개 경합, PDF 리소스 및 호환 API 검증."""
from pathlib import Path

import pytest
from pypdf import PdfReader, PdfWriter

from pdf_helper import service
from pdf_helper.merge_control import MergeControl, MergeCancelled
from pdf_helper.output_publish import publish_directory
from pdf_helper.pdf_utilities import PdfOptions, optimize_pdf, split_destination


def make_pdf(path, password=None):
    writer = PdfWriter()
    try:
        writer.add_blank_page(width=100, height=200)
        if password:
            writer.encrypt(password, algorithm="AES-256")
        with path.open("wb") as stream:
            writer.write(stream)
    finally:
        writer.close()


def test_publish_directory_rejects_existing_empty_target(tmp_path):
    stage = tmp_path / "stage"
    target = tmp_path / "target"
    stage.mkdir()
    target.mkdir()
    (stage / "part.pdf").write_bytes(b"new")
    with pytest.raises(FileExistsError):
        publish_directory(stage, target)
    assert list(target.iterdir()) == []
    assert (stage / "part.pdf").read_bytes() == b"new"


def test_publish_directory_moves_all_files(tmp_path):
    stage = tmp_path / "stage"
    target = tmp_path / "새 결과"
    stage.mkdir()
    (stage / "part.pdf").write_bytes(b"new")
    publish_directory(stage, target)
    assert not stage.exists()
    assert (target / "part.pdf").read_bytes() == b"new"


def test_split_commit_race_preserves_empty_directory(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source)
    output.write_bytes(b"old")
    destination = split_destination(output)
    control = MergeControl()

    def progress(event):
        if event.phase == "committing":
            # 사전 검사 이후, 실제 공개 직전에 다른 프로세스가 폴더를 만든 상황.
            destination.mkdir()

    with pytest.raises(FileExistsError):
        service.merge_documents(
            [source], output, options=PdfOptions(split_every=1),
            control=control, report_progress=progress,
        )
    assert destination.is_dir() and list(destination.iterdir()) == []
    assert output.read_bytes() == b"old"
    assert not list(tmp_path.glob(".pdf-helper-split-*"))


def test_split_commit_race_preserves_existing_file(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source)
    destination = split_destination(output)

    def progress(event):
        if event.phase == "committing":
            destination.write_bytes(b"external file")

    with pytest.raises(FileExistsError):
        service.merge_documents(
            [source], output, options=PdfOptions(split_every=1),
            control=MergeControl(), report_progress=progress,
        )
    assert destination.read_bytes() == b"external file"
    assert not list(tmp_path.glob(".pdf-helper-split-*"))


@pytest.mark.parametrize("mode", ["success", "cancel", "missing_password", "append_error"])
def test_reader_is_closed_after_each_input(tmp_path, monkeypatch, mode):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source, "secret" if mode in ("cancel", "missing_password") else None)
    opened = []
    real_reader = service.PdfReader

    def tracking_reader(*args, **kwargs):
        reader = real_reader(*args, **kwargs)
        opened.append(reader.stream)
        return reader

    monkeypatch.setattr(service, "PdfReader", tracking_reader)
    if mode == "success":
        assert service.merge_documents([source], output) == 1
        assert len(PdfReader(output).pages) == 1
    elif mode == "cancel":
        with pytest.raises(MergeCancelled):
            service.merge_documents([source], output, request_password=lambda *args: None)
    elif mode == "missing_password":
        with pytest.raises(ValueError, match="비밀번호"):
            service.merge_documents([source], output)
    else:
        def fail(*args, **kwargs):
            raise RuntimeError("append failed")
        monkeypatch.setattr(PdfWriter, "append", fail)
        with pytest.raises(RuntimeError, match="append failed"):
            service.merge_documents([source], output)
    assert opened and all(stream.closed for stream in opened)


def test_compression_api_new_and_legacy():
    calls = []

    class Modern:
        pages = []
        def compress_identical_objects(self, *, remove_duplicates, remove_unreferenced):
            calls.append((remove_duplicates, remove_unreferenced))

    class Legacy:
        pages = []
        def compress_identical_objects(self, *, remove_identicals, remove_orphans):
            calls.append((remove_identicals, remove_orphans))

    for writer in (Modern(), Legacy()):
        optimize_pdf(writer, lambda: None)
    assert calls == [(True, True), (True, True)]
