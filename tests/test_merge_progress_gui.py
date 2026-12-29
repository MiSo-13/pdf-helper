"""병합 진행률과 작업 취소 GUI 회귀 테스트."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox
from pypdf import PdfReader, PdfWriter

from pdf_helper.merge_control import MergeProgress
from pdf_helper.settings import SettingsStore
from pdf_helper.window import PdfHelperWindow
from pdf_helper import workers as worker_module


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def wait_for(predicate):
    deadline = time.monotonic() + 8
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


def setup_window(tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.StandardButton.Yes)
    window = PdfHelperWindow()
    window.settings = SettingsStore(tmp_path / "settings.json")
    paths = []
    for index in range(2):
        source = tmp_path / f"{index}.pdf"
        writer = PdfWriter()
        writer.add_blank_page(width=100 + index, height=400)
        with source.open("wb") as stream:
            writer.write(stream)
        writer.close()
        paths.append(str(source))
    window.files.add_paths(paths)
    output = tmp_path / "merged.pdf"
    window.output_field.setText(str(output))
    window.encrypt_checkbox.setChecked(False)
    return window, paths, output


def test_real_merge_progress_and_completion(app, tmp_path, monkeypatch):
    window, paths, output = setup_window(tmp_path, monkeypatch)
    try:
        window.show()
        window._start_merge()
        wait_for(lambda: window.thread is None)
        assert window.merge_progress.value() == window.merge_progress.maximum() == 3
        assert window.merge_button.isEnabled() and window.files.isEnabled()
        assert not window.cancel_button.isVisible()
        assert all("처리 완료" in window.files.item(i).text() for i in range(2))
        assert "2페이지" in window.status_label.text()
        assert len(PdfReader(output).pages) == 2
    finally:
        window.close()


def test_cancel_button_remains_enabled_and_worker_can_cancel(app, tmp_path, monkeypatch):
    window, paths, output = setup_window(tmp_path, monkeypatch)
    output.write_bytes(b"previous result")

    def slow_merge(inputs, destination, password, **kwargs):
        from pathlib import Path
        control = kwargs["control"]
        kwargs["report_progress"](MergeProgress("converting", 0, 2, 0, 0, Path(inputs[0])))
        deadline = time.monotonic() + 6
        while time.monotonic() < deadline:
            control.checkpoint()
            time.sleep(0.02)
        raise AssertionError("GUI 취소 요청이 전달되지 않았습니다.")

    monkeypatch.setattr(worker_module, "merge_documents", slow_merge)
    try:
        window.show()
        window._start_merge()
        wait_for(lambda: "Word 변환 중" in window.files.item(0).text())
        assert window.cancel_button.isEnabled() and window.cancel_button.isVisible()
        assert not window.files.isEnabled() and not window.merge_button.isEnabled()
        window.cancel_button.click()
        assert not window.cancel_button.isEnabled()
        wait_for(lambda: window.thread is None)
        assert "병합 취소" in window.status_label.text()
        assert "취소" in window.files.item(0).text()
        assert "미처리" in window.files.item(1).text()
        assert output.read_bytes() == b"previous result"
        assert window.files.isEnabled() and window.merge_button.isEnabled()
        assert not window.cancel_button.isVisible()
    finally:
        if window.thread is not None:
            window._cancel_merge()
            wait_for(lambda: window.thread is None)
        window.close()


def test_commit_stage_disables_cancel_without_premature_100_percent(app, tmp_path, monkeypatch):
    window, paths, output = setup_window(tmp_path, monkeypatch)
    try:
        window.merge_progress.setRange(0, 3)
        window.cancel_button.setEnabled(True)
        window._merge_progress_changed(MergeProgress("committing", 2, 2, 2))
        assert not window.cancel_button.isEnabled()
        assert window.merge_progress.value() == 2
        assert "취소 불가" in window.status_label.text()
        window._merge_progress_changed(MergeProgress("done", 2, 2, 2))
        assert window.merge_progress.value() == 3
    finally:
        window.close()
