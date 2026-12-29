"""PDF 부가 기능의 UI 설정과 작업 스레드 연동 검증."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
import pytest
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QMessageBox
from pypdf import PdfReader, PdfWriter

from pdf_helper.pdf_utilities import PdfOptions, split_destination
from pdf_helper.settings import SettingsStore
from pdf_helper.window import PdfHelperWindow


@pytest.fixture(scope="module")
def app():
    yield QApplication.instance() or QApplication([])


def test_options_and_split_save(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)
    window = PdfHelperWindow()
    window.settings = SettingsStore(tmp_path / "settings.json")
    source = tmp_path / "source.pdf"
    output = tmp_path / "result.pdf"
    writer = PdfWriter()
    for width in (100, 200, 300):
        writer.add_blank_page(width=width, height=400)
    with source.open("wb") as stream:
        writer.write(stream)
    writer.close()
    try:
        assert window._pdf_options() == PdfOptions()
        window.files.add_paths([str(source)])
        window.output_field.setText(str(output))
        window.encrypt_checkbox.setChecked(False)
        window.compress_checkbox.setChecked(True)
        window.bookmarks_checkbox.setChecked(True)
        window.numbering_checkbox.setChecked(True)
        window.split_checkbox.setChecked(True)
        window.split_spin.setValue(2)
        assert window.split_spin.isEnabled()
        assert str(split_destination(output)) in window.split_hint.text()
        assert window._pdf_options() == PdfOptions(True, True, True, 2)
        window._start_merge()
        deadline = time.monotonic() + 8
        while window.thread is not None and time.monotonic() < deadline:
            QTest.qWait(20)
        assert window.thread is None
        assert window.merge_button.isEnabled()
        assert window.merge_progress.value() == window.merge_progress.maximum()
        assert not output.exists()
        parts = sorted(split_destination(output).glob("*.pdf"))
        assert [len(PdfReader(part).pages) for part in parts] == [2, 1]
        assert "3 / 3" in PdfReader(parts[1]).pages[0].extract_text()
        assert window._result_location == str(split_destination(output))
    finally:
        window.close()
