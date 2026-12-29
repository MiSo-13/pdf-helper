"""이미지 추가, 미리보기, Ctrl+V 및 혼합 선택 GUI 회귀 테스트."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
import pytest
from PIL import Image
from PyQt6.QtCore import QMimeData, QUrl, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QFileDialog

from pdf_helper.window import PdfHelperWindow


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def wait_for(predicate):
    deadline = time.monotonic() + 5
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


def test_image_menu_preview_and_page_edit_disabled(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    path = tmp_path / "한글.JPG"
    with Image.new("RGB", (200, 100), "green") as image:
        image.save(path)
    window = PdfHelperWindow()
    observed = []

    def pick(*args, **kwargs):
        observed.append((args[3], kwargs["options"]))
        return [str(path)], "이미지"

    monkeypatch.setattr(QFileDialog, "getOpenFileNames", pick)
    try:
        window.show()
        action = next(a for a in window.add_button.menu().actions() if a.text() == "이미지 추가")
        action.trigger()
        wait_for(lambda: not window.preview._image.isNull())
        assert "*.JPG" in observed[0][0]
        assert observed[0][1] & QFileDialog.Option.DontUseNativeDialog
        assert window.files.paths() == [str(path.resolve())]
        assert "1페이지" in window.files.item(0).text()
        assert "200 × 100px" in window.preview.info.text()
        assert "A4" in window.preview.info.text()
        assert not window.page_edit_button.isEnabled()
        assert not window.preview.next.isEnabled()
        assert not window.preview.unlock.isVisible()
    finally:
        window.close()


def test_image_clipboard_and_preview_selection(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    first = tmp_path / "first.png"
    second = tmp_path / "second.jpeg"
    for path in (first, second):
        with Image.new("RGB", (100, 200), "red") as image:
            image.save(path)
    window = PdfHelperWindow()
    try:
        window.show()
        window.activateWindow()
        app.processEvents()
        window.files.setFocus()
        wait_for(lambda: window.isActiveWindow() and window.files.hasFocus())
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(first)), QUrl.fromLocalFile(str(second))])
        QApplication.clipboard().setMimeData(mime)
        QTest.keyClick(window.files, Qt.Key.Key_V, Qt.KeyboardModifier.ControlModifier)
        wait_for(lambda: window.files.count() == 2)
        window.files.setCurrentRow(1)
        wait_for(lambda: "second.jpeg" in window.preview.info.text())
        assert window.files.paths() == [str(first.resolve()), str(second.resolve())]
        assert not window.preview._image.isNull()
    finally:
        window.close()
