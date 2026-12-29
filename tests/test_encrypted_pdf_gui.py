"""암호화 입력 PDF의 GUI 비밀번호 요청 및 스레드 회귀 테스트."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
import pytest
from pypdf import PdfReader, PdfWriter
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QInputDialog, QLineEdit, QMessageBox

from pdf_helper.window import FileList, PdfHelperWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_pdf_status_keeps_file_path_and_order(app, tmp_path):
    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    first.touch()
    second.touch()
    widget = FileList()
    widget.add_paths([str(first), str(second)])
    widget.set_pdf_status(str(second.resolve()), "비밀번호 필요")
    item = widget.takeItem(1)
    widget.insertItem(0, item)
    widget.renumber()
    assert widget.paths() == [str(second.resolve()), str(first.resolve())]
    assert widget.item(0).text().startswith("1.  ")
    assert "비밀번호 필요" in widget.item(0).text()
    assert "암호 확인 전" in widget.item(1).text()
    widget.reset_pdf_statuses()
    assert "암호 확인 전" in widget.item(0).text()
    widget.close()


def test_password_prompt_masks_input_and_cancel(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    window = PdfHelperWindow()
    seen = []

    def get_text(parent, title, label, mode):
        seen.append((label, mode))
        return "ignored-secret", False

    monkeypatch.setattr(QInputDialog, "getText", get_text)
    request = {"path": tmp_path / "한글.pdf", "retry": True, "password": None}
    window._request_input_password(request)
    assert request["password"] is None
    assert "한글.pdf" in seen[0][0]
    assert "다시 입력" in seen[0][0]
    assert seen[0][1] == QLineEdit.EchoMode.Password
    window.close()


def test_worker_requests_password_on_gui_thread(app, tmp_path, monkeypatch):
    from PyQt6.QtCore import QThread
    from pdf_helper.settings import SettingsStore

    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)
    window = PdfHelperWindow()
    window.settings = SettingsStore(tmp_path / "settings.json")
    source = tmp_path / "locked.pdf"
    output = tmp_path / "result.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=111, height=300)
    writer.encrypt("old-secret", algorithm="AES-256")
    with source.open("wb") as stream:
        writer.write(stream)
    writer.close()

    calls = []

    def get_text(parent, title, label, mode):
        calls.append(QThread.currentThread() == app.thread())
        return "old-secret", True

    monkeypatch.setattr(QInputDialog, "getText", get_text)
    window.files.add_paths([str(source)])
    window.output_field.setText(str(output))
    window.password_field.setText("new-secret")
    window._start_merge()
    deadline = time.monotonic() + 8
    while window.thread is not None and time.monotonic() < deadline:
        QTest.qWait(20)
    assert window.thread is None
    assert calls == [True]
    assert window.merge_button.isEnabled()
    assert "비밀번호 필요" in window.files.item(0).text()
    reader = PdfReader(output)
    assert reader.decrypt("new-secret")
    assert len(reader.pages) == 1
    window.close()
