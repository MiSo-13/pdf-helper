"""페이지 편집창 및 메인 목록/병합 연결 회귀 테스트."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import time
import pytest
from PyQt6.QtCore import QItemSelectionModel, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QInputDialog, QMessageBox
from pypdf import PdfReader, PdfWriter

from pdf_helper.page_editor import PageEditorDialog
from pdf_helper.page_plan import PageEdit, PagePlan, file_signature
from pdf_helper.settings import SettingsStore
from pdf_helper.window import FileList, PdfHelperWindow


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def make_pdf(path, password=None):
    writer = PdfWriter()
    for width in (100, 200, 300, 350):
        writer.add_blank_page(width=width, height=400)
    if password:
        writer.encrypt(password, algorithm="AES-256")
    with path.open("wb") as stream:
        writer.write(stream)
    writer.close()


def wait_for(predicate):
    deadline = time.monotonic() + 6
    while not predicate() and time.monotonic() < deadline:
        QTest.qWait(20)
    assert predicate()


def test_editor_range_move_rotate_delete_reset_and_cancel(app, tmp_path):
    source = tmp_path / "file.pdf"
    make_pdf(source)
    dialog = PageEditorDialog(str(source))
    try:
        dialog.show()
        wait_for(lambda: dialog.plan is not None and not dialog.preview._image.isNull())
        assert dialog.model.rowCount() == 4
        assert dialog.pages.currentIndex().row() == 0
        dialog.range_input.setText("4,2-3")
        dialog.range_button.click()
        assert dialog.plan.pages == (PageEdit(3), PageEdit(1), PageEdit(2))
        dialog.range_input.setText("2,2")
        dialog.range_button.click()
        assert dialog.model.rowCount() == 3 and "중복" in dialog.message.text()
        dialog.rotate_right.click()
        assert dialog.plan.pages[0] == PageEdit(3, 90)
        wait_for(lambda: dialog.preview._index == 3 and not dialog.preview._image.isNull())
        assert dialog.preview._display_rotation == 90
        assert dialog.preview.canvas.pixmap().width() > dialog.preview.canvas.pixmap().height()
        dialog.down.click()
        assert dialog.plan.pages[1] == PageEdit(3, 90)
        dialog.delete.click()
        assert dialog.plan.pages == (PageEdit(1), PageEdit(2))
        dialog.pages.selectAll()
        assert not dialog.delete.isEnabled()
        dialog.reset.click()
        assert dialog.plan.is_original
        dialog.reject()
        assert dialog.result_plan is None
    finally:
        dialog.preview.clear_passwords()
        dialog.close()


def test_editor_encrypted_pdf_uses_existing_password(app, tmp_path, monkeypatch):
    source = tmp_path / "locked.pdf"
    make_pdf(source, "secret")
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: pytest.fail("암호 입력창 중복 표시"))
    dialog = PageEditorDialog(str(source), password="secret")
    try:
        dialog.show()
        wait_for(lambda: dialog.plan is not None)
        assert dialog.preview.known_passwords([str(source)]) == ("secret",)
        dialog.range_input.setText("4,1")
        dialog.range_button.click()
        dialog.accept()
        assert dialog.result() == QDialog.DialogCode.Accepted
        assert dialog.result_plan.pages == (PageEdit(3), PageEdit(0))
    finally:
        dialog.preview.clear_passwords()
        dialog.close()


def test_file_list_plan_survives_reorder_and_removed_file_is_fresh(app, tmp_path):
    first = tmp_path / "one.pdf"
    second = tmp_path / "two.pdf"
    make_pdf(first)
    make_pdf(second)
    files = FileList()
    files.add_paths([str(first), str(second)])
    plan = PagePlan.original(4, file_signature(first)).select_range("4,1")
    files.set_page_plan(files.item(0), plan)
    assert files.page_plan(files.item(0)) == plan
    assert "병합 2/4페이지" in files.item(0).text()
    item = files.takeItem(0)
    files.insertItem(1, item)
    files.renumber()
    assert files.page_plans() == {str(first.resolve()): plan}
    files.takeItem(1)
    files.add_paths([str(first)])
    assert files.page_plans() == {}
    files.close()


def test_main_worker_applies_page_plan(app, tmp_path, monkeypatch):
    monkeypatch.setattr(PdfHelperWindow, "_check_dependencies", lambda self: None)
    monkeypatch.setattr(QMessageBox, "information", lambda *args: None)
    monkeypatch.setattr(QMessageBox, "critical", lambda *args: None)
    source = tmp_path / "source.pdf"
    output = tmp_path / "merged.pdf"
    make_pdf(source)
    window = PdfHelperWindow()
    window.settings = SettingsStore(tmp_path / "settings.json")
    try:
        window.files.add_paths([str(source)])
        plan = PagePlan.original(4, file_signature(source)).select_range("4,1").rotate([0], 90)

        def accept_editor(dialog):
            dialog.result_plan = plan
            return QDialog.DialogCode.Accepted

        monkeypatch.setattr(PageEditorDialog, "exec", accept_editor)
        window._edit_pages()
        assert window.files.page_plans() == {str(source.resolve()): plan}
        window.output_field.setText(str(output))
        window.encrypt_checkbox.setChecked(False)
        window._start_merge()
        wait_for(lambda: window.thread is None)
        reader = PdfReader(output)
        assert [int(page.mediabox.width) for page in reader.pages] == [350, 100]
        assert [page.rotation for page in reader.pages] == [90, 0]
    finally:
        window.close()
