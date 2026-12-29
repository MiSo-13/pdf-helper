"""병합 진행 상태 및 협력적 취소 회귀 테스트."""
from pathlib import Path
import subprocess
import sys
import threading

import pytest
from pypdf import PdfReader, PdfWriter

from pdf_helper import service
from pdf_helper.conversion_process import run_cancellable
from pdf_helper.merge_control import MergeCancelled, MergeControl
from pdf_helper.page_plan import PagePlan, file_signature


def make_pdf(path, widths, password=None):
    writer = PdfWriter()
    try:
        for width in widths:
            writer.add_blank_page(width=width, height=400)
        if password is not None:
            writer.encrypt(password, algorithm="AES-256")
        with path.open("wb") as stream:
            writer.write(stream)
    finally:
        writer.close()


def test_progress_includes_conversion_password_edit_encryption_and_commit(tmp_path, monkeypatch):
    first = tmp_path / "first.pdf"
    word = tmp_path / "word.docx"
    converted = tmp_path / "converted.pdf"
    locked = tmp_path / "locked.pdf"
    output = tmp_path / "merged.pdf"
    make_pdf(first, [100, 200])
    word.write_text("mock")
    make_pdf(converted, [300])
    make_pdf(locked, [400, 500], "old-secret")
    control = MergeControl()
    events = []
    plan = PagePlan.original(2, file_signature(first)).select_range("2")

    def convert(path, directory, *, control):
        assert path == word
        assert control is not None
        return converted

    monkeypatch.setattr(service, "convert_word_to_pdf", convert)
    assert service.merge_documents(
        [first, word, locked], output, "new-secret", control=control,
        report_progress=events.append, request_password=lambda *args: "old-secret",
        page_plans={first: plan},
    ) == 4
    phases = [e.phase for e in events]
    assert phases == [
        "validating", "reading", "appending", "file_done",
        "converting", "reading", "appending", "file_done",
        "reading", "password", "reading", "appending", "file_done",
        "encrypting", "writing", "committing", "done",
    ]
    completed = [e for e in events if e.phase == "file_done"]
    assert [(e.index, e.completed, e.pages) for e in completed] == [(0, 1, 1), (1, 2, 2), (2, 3, 4)]
    assert all(e.total == 3 for e in events)
    assert events[-1].completed == 3 and events[-1].pages == 4
    assert not control.request_cancel()
    reader = PdfReader(output)
    assert reader.decrypt("new-secret")
    assert [int(p.mediabox.width) for p in reader.pages] == [200, 300, 400, 500]


@pytest.mark.parametrize("phase", ["validating", "reading", "appending", "file_done", "encrypting", "writing"])
@pytest.mark.parametrize("existing", [True, False])
def test_cancel_before_commit_preserves_destination(tmp_path, phase, existing):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source, [100, 200])
    original = source.read_bytes()
    if existing:
        output.write_bytes(b"previous result")
    control = MergeControl()
    events = []

    def progress(event):
        events.append(event.phase)
        if event.phase == phase:
            assert control.request_cancel()

    with pytest.raises(MergeCancelled):
        service.merge_documents([source], output, "new-secret", control=control, report_progress=progress)
    assert phase in events
    assert "committing" not in events and "done" not in events
    assert source.read_bytes() == original
    assert output.read_bytes() == b"previous result" if existing else not output.exists()
    assert not list(tmp_path.glob(".pdf-helper-*.pdf"))


def test_cancel_during_write_removes_staged_file(tmp_path, monkeypatch):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source, [100])
    output.write_bytes(b"previous result")
    control = MergeControl()
    original_write = service.PdfWriter.write

    def write_and_cancel(self, stream):
        result = original_write(self, stream)
        assert control.request_cancel()
        return result

    monkeypatch.setattr(service.PdfWriter, "write", write_and_cancel)
    with pytest.raises(MergeCancelled):
        service.merge_documents([source], output, control=control)
    assert output.read_bytes() == b"previous result"
    assert not list(tmp_path.glob(".pdf-helper-*.pdf"))


def test_cancel_after_commit_barrier_is_rejected(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source, [100])
    control = MergeControl()
    decisions = []

    def progress(event):
        if event.phase == "committing":
            decisions.append(control.request_cancel())

    assert service.merge_documents([source], output, control=control, report_progress=progress) == 1
    assert decisions == [False]
    assert len(PdfReader(output).pages) == 1


def test_cancel_at_password_request_does_not_prompt(tmp_path):
    source = tmp_path / "locked.pdf"
    output = tmp_path / "output.pdf"
    make_pdf(source, [100], "secret")
    control = MergeControl()

    def progress(event):
        if event.phase == "password":
            control.request_cancel()

    with pytest.raises(MergeCancelled):
        service.merge_documents(
            [source], output, control=control, report_progress=progress,
            request_password=lambda *args: pytest.fail("취소 후 암호 요청 금지"),
        )
    assert not output.exists()


def test_pre_cancelled_process_does_not_start(monkeypatch):
    control = MergeControl()
    control.request_cancel()
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **kw: pytest.fail("취소 후 실행 금지"))
    with pytest.raises(MergeCancelled):
        run_cancellable(["unused"], control)


def test_cancellable_subprocess_returns_output():
    result = run_cancellable(
        [sys.executable, "-c", "print('converted')"], MergeControl(), timeout=10
    )
    assert result.returncode == 0 and result.stdout.strip() == "converted"


def test_cancellable_subprocess_stops_running_process(tmp_path):
    control = MergeControl()
    started = tmp_path / "started"
    finished = tmp_path / "finished"
    code = (
        "from pathlib import Path; import time, sys; "
        "Path(sys.argv[1]).touch(); time.sleep(20); Path(sys.argv[2]).touch()"
    )
    # 실제 프로세스 시작을 확인하고 취소한다.
    import time
    def cancel_after_start():
        deadline = time.monotonic() + 5
        while not started.exists() and time.monotonic() < deadline:
            time.sleep(0.02)
        control.request_cancel()

    thread = threading.Thread(target=cancel_after_start)
    thread.start()
    try:
        with pytest.raises(MergeCancelled):
            run_cancellable([sys.executable, "-c", code, str(started), str(finished)],
                            control, timeout=10)
    finally:
        thread.join()
    assert started.exists() and not finished.exists()


def test_cancellable_subprocess_timeout():
    with pytest.raises(subprocess.TimeoutExpired):
        run_cancellable([sys.executable, "-c", "import time; time.sleep(20)"],
                        MergeControl(), timeout=0.3)


def test_word_conversion_passes_control_and_preserves_result(tmp_path, monkeypatch):
    word = tmp_path / "file.docx"
    output = tmp_path / "output.pdf"
    word.write_text("mock")
    output.write_bytes(b"previous result")
    control = MergeControl()
    monkeypatch.setattr(service, "find_libreoffice", lambda: "soffice")

    def cancel_conversion(command, passed_control, timeout):
        assert passed_control is control
        assert timeout == 120
        assert any(arg.startswith("-env:UserInstallation=") for arg in command)
        control.request_cancel()
        control.checkpoint()

    monkeypatch.setattr(service, "run_cancellable", cancel_conversion)
    with pytest.raises(MergeCancelled):
        service.merge_documents([word], output, control=control)
    assert output.read_bytes() == b"previous result"
