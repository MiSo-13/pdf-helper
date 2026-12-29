"""창 수명, 모달 및 작은 화면 부가 기능 회귀 검증."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QGroupBox

from pdf_helper.window import PdfHelperWindow


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def test_close_stops_dependency_timer(app, monkeypatch):
    calls = []
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: calls.append(True))
    window = PdfHelperWindow()
    window.show()
    assert window._dependency_timer.isActive()
    window.close()
    QTest.qWait(250)
    assert calls == []
    assert not window._dependency_timer.isActive()


def test_modal_defers_dependency_prompt(app, monkeypatch):
    from pdf_helper import window as window_module
    monkeypatch.setattr(window_module, "is_installed", lambda: pytest.fail("모달 중 설치 확인 금지"))
    window = PdfHelperWindow()
    dialog = QDialog(window)
    dialog.setModal(True)
    try:
        window.show()
        dialog.show()
        app.processEvents()
        assert app.activeModalWidget() is dialog
        window._check_dependencies()
        assert window._dependency_timer.isActive()
    finally:
        dialog.close()
        window.close()


def test_editing_blocks_close_and_merge(app):
    window = PdfHelperWindow()
    try:
        window.show()
        window._editing_pages = True
        assert not window.close()
        assert window.isVisible()
        window._start_merge()
        assert window.thread is None
    finally:
        window._editing_pages = False
        window.close()


def test_utility_panel_collapses_without_losing_options(app, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    window = PdfHelperWindow()
    try:
        window.show()
        group = next(group for group in window.findChildren(QGroupBox)
                     if group.title() == "결과 PDF 옵션")
        assert not group.isVisible()
        window.utility_toggle.click()
        assert group.isVisible()
        window.compress_checkbox.setChecked(True)
        window.split_checkbox.setChecked(True)
        window.split_spin.setValue(3)
        window.utility_toggle.click()
        assert not group.isVisible()
        assert window._pdf_options().compress
        assert window._pdf_options().split_every == 3
        assert "압축" in window.utility_toggle.text()
        assert "3p 분할" in window.utility_toggle.text()
    finally:
        window.close()
