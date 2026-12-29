"""Qt 미리보기 선택, 페이지 이동, 암호 및 오래된 요청 무시 테스트."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QInputDialog
from pypdf import PdfWriter

from pdf_helper.preview_panel import PdfPreviewPanel
from pdf_helper.window import PdfHelperWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def make_pdf(path, password=None):
    writer = PdfWriter()
    for width in (300, 600):
        writer.add_blank_page(width=width, height=400)
    if password:
        writer.encrypt(password, algorithm="AES-256")
    with path.open("wb") as handle:
        writer.write(handle)
    writer.close()


def wait_for(predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


def test_window_preview_and_file_metadata(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    path = tmp_path / "test.pdf"
    make_pdf(path)
    window = PdfHelperWindow()
    try:
        window.show()
        window.files.add_paths([str(path)])
        wait_for(lambda: window.preview.page_label.text() == "1 / 2" and not window.preview._image.isNull())
        assert "2페이지" in window.files.item(0).text()
        assert " B" in window.files.item(0).text() or " KB" in window.files.item(0).text()
        window.preview.next.click()
        wait_for(lambda: window.preview.page_label.text() == "2 / 2" and not window.preview._image.isNull())
        assert not window.preview.next.isEnabled()
        window.preview.larger.click()
        assert window.preview._zoom > 1
        window.preview.fit.click()
        assert window.preview._zoom == 1
        window.preview_toggle.setChecked(False)
        assert not window.preview.isVisible()
        assert window.preview._image.isNull()
        window.preview_toggle.setChecked(True)
        wait_for(lambda: not window.preview._image.isNull())
    finally:
        window.close()


def test_password_preview_retries_and_prunes(app, tmp_path, monkeypatch):
    path = tmp_path / "locked.pdf"
    make_pdf(path, "secret")
    panel = PdfPreviewPanel()
    answers = iter([("wrong", True), ("secret", True)])
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: next(answers))
    try:
        panel.show()
        panel.set_document(str(path))
        wait_for(panel.unlock.isVisible)
        panel.unlock.click()
        wait_for(lambda: panel.unlock.isVisible() and "올바르지" in panel.info.text())
        panel.unlock.click()
        wait_for(lambda: not panel._image.isNull())
        assert panel.known_passwords([str(path)]) == ("secret",)
        panel.prune_passwords([])
        assert panel.known_passwords([str(path)]) == ()
        assert panel._image.isNull()
    finally:
        panel.clear_passwords()
        panel.close()


def test_switch_to_word_discards_inflight_preview(app, tmp_path):
    path = tmp_path / "test.pdf"
    make_pdf(path)
    panel = PdfPreviewPanel()
    try:
        panel.show()
        panel.set_document(str(path))
        panel._debounce.stop()
        panel._launch()
        panel.set_document(str(tmp_path / "test.docx"))
        wait_for(lambda: not panel._active)
        assert "Word" in panel.info.text()
        assert panel._image.isNull()
    finally:
        panel.close()


def test_invalid_preview_does_not_disable_merge(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    path = tmp_path / "invalid.pdf"
    path.write_bytes(b"invalid")
    window = PdfHelperWindow()
    try:
        window.show()
        window.files.add_paths([str(path)])
        wait_for(lambda: "미리보기를 표시할 수 없습니다" in window.preview.info.text())
        assert window.merge_button.isEnabled()
    finally:
        window.close()
