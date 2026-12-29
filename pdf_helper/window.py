"""여러 파일을 원하는 순서로 병합하는 PyQt6 UI."""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import QObject, QThread, Qt, QTimer, QEvent, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QAction, QGuiApplication
from PyQt6.QtWidgets import (
    QAbstractItemView, QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QInputDialog,
    QListWidget, QMainWindow, QMenu, QMessageBox, QPushButton, QToolButton,
    QVBoxLayout, QWidget, QApplication, QSplitter, QDialog, QProgressBar, QSpinBox, QGroupBox,
)

from .service import SUPPORTED_SUFFIXES, MergeCancelled, generate_password, merge_documents
from .dependencies import install_command, install_libreoffice, is_installed
from .install_guide import installation_guide
from .diagnostics import event as record_event, log_exception
from .settings import SettingsStore
from .preview import format_file_size
from .preview_panel import PdfPreviewPanel
from .page_plan import PagePlan
from .page_editor import PageEditorDialog
from .merge_control import MergeControl, MergeProgress
from .pdf_utilities import PdfOptions, split_destination
from .image_conversion import IMAGE_SUFFIXES


class FileList(QListWidget):
    """외부 파일 드롭과 목록 내부 드래그 순서 변경을 동시에 허용한다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setAlternatingRowColors(True)
        self.setDropIndicatorShown(True)
        self.setAcceptDrops(True)

    def renumber(self, row: int | None = None):
        """파일 목록의 현재 행 번호를 병합 순서로 표시한다."""
        for index in range(self.count()) if row is None else (row,):
            item = self.item(index)
            path = Path(item.data(Qt.ItemDataRole.UserRole))
            status = item.data(Qt.ItemDataRole.UserRole + 1)
            suffix = f" · {status or '암호 확인 전'}" if path.suffix.lower() == ".pdf" else ""
            size = item.data(Qt.ItemDataRole.UserRole + 2)
            pages = item.data(Qt.ItemDataRole.UserRole + 3)
            details = [format_file_size(size)] if size is not None else []
            plan_data = item.data(Qt.ItemDataRole.UserRole + 4)
            if plan_data is not None:
                plan = PagePlan.from_data(plan_data)
                details.append(f"병합 {len(plan.pages)}/{plan.source_count}페이지 · 편집")
            elif pages:
                details.append(f"{pages}페이지")
            elif path.suffix.lower() in IMAGE_SUFFIXES:
                details.append("A4 1페이지 예정")
            info = " · " + " · ".join(details) if details else ""
            progress = item.data(Qt.ItemDataRole.UserRole + 5)
            task = f" · [{progress}]" if progress else ""
            item.setText(f"{index + 1}.  {path.name}  ({path.suffix[1:].upper()}){info}{suffix}{task}")

    def reset_merge_states(self):
        for index in range(self.count()):
            self.item(index).setData(Qt.ItemDataRole.UserRole + 5, "대기")
        self.renumber()

    def set_merge_state(self, row: int, status: str):
        if 0 <= row < self.count():
            self.item(row).setData(Qt.ItemDataRole.UserRole + 5, status)
            self.renumber(row)

    def finish_merge_states(self, active: int | None, outcome: str):
        for index in range(self.count()):
            item = self.item(index)
            state = item.data(Qt.ItemDataRole.UserRole + 5)
            if state != "처리 완료":
                item.setData(Qt.ItemDataRole.UserRole + 5, outcome if index == active else "미처리")
        self.renumber()

    def page_plan(self, item) -> PagePlan | None:
        data = item.data(Qt.ItemDataRole.UserRole + 4)
        return PagePlan.from_data(data) if data is not None else None

    def set_page_plan(self, item, plan: PagePlan):
        item.setData(Qt.ItemDataRole.UserRole + 4, None if plan.is_original else plan.to_data())
        self.renumber()

    def page_plans(self) -> dict[str, PagePlan]:
        result = {}
        for index in range(self.count()):
            item = self.item(index)
            plan = self.page_plan(item)
            if plan is not None:
                result[item.data(Qt.ItemDataRole.UserRole)] = plan
        return result

    def set_document_info(self, path: str, count: int, status: str):
        for index in range(self.count()):
            item = self.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == path:
                item.setData(Qt.ItemDataRole.UserRole + 3, count or None)
                item.setData(Qt.ItemDataRole.UserRole + 1, status)
        self.renumber()

    def set_pdf_status(self, path: str, status: str):
        for index in range(self.count()):
            item = self.item(index)
            if item.data(Qt.ItemDataRole.UserRole) == path:
                item.setData(Qt.ItemDataRole.UserRole + 1, status)
        self.renumber()

    def reset_pdf_statuses(self):
        for index in range(self.count()):
            self.item(index).setData(Qt.ItemDataRole.UserRole + 1, None)
        self.renumber()

    def _external_files(self, event):
        # 내부 드래그는 반드시 Qt의 InternalMove 경로에 위임한다.
        if event.source() is self:
            return None
        return self.extract_paths(event.mimeData())

    @staticmethod
    def extract_paths(mime):
        # X11 파일 관리자는 text/uri-list 이외의 MIME으로 경로를 전달하기도 한다.
        if mime.hasUrls():
            paths = [str(Path(url.toLocalFile())) for url in mime.urls() if url.isLocalFile()]
            if paths:
                return paths
        if mime.hasText():
            from PyQt6.QtCore import QUrl
            urls = [QUrl(line.strip()) for line in mime.text().splitlines() if line.strip().startswith("file://")]
            paths = [str(Path(url.toLocalFile())) for url in urls if url.isLocalFile()]
            if paths:
                return paths
        return None

    def dragEnterEvent(self, event):
        record_event("DRAG_ENTER", source_internal=event.source() is self,
                     urls=event.mimeData().hasUrls(), formats=",".join(event.mimeData().formats())[:200])
        if self._external_files(event) is not None:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if self._external_files(event) is not None:
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        paths = self._external_files(event)
        record_event("DROP_RECEIVED", kind="internal" if paths is None else "external", count=len(paths or []))
        if paths is None:
            try:
                super().dropEvent(event)
            except Exception:
                log_exception("internal_drop")
                raise
            QTimer.singleShot(0, self.renumber)
            record_event("INTERNAL_DROP_FINISHED", count=self.count())
            return
        event.acceptProposedAction()
        # Qt의 dropEvent 도중 model을 직접 변경하지 않고 이벤트 이후 처리한다.
        QTimer.singleShot(0, lambda selected=list(paths): self.add_paths(selected))

    def add_paths(self, paths):
        if not self.isEnabled():
            return
        record_event("FILES_ADD_START", requested=len(paths), current=self.count())
        existing = {self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())}
        skipped = []
        for raw in paths:
            path = Path(raw).expanduser().resolve()
            if not path.is_file() or path.suffix.lower() not in SUPPORTED_SUFFIXES:
                skipped.append(str(raw))
                continue
            if str(path) in existing:
                continue
            from PyQt6.QtWidgets import QListWidgetItem
            item = QListWidgetItem(f"{path.name}  ({path.suffix.lower()[1:].upper()})")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            try:
                item.setData(Qt.ItemDataRole.UserRole + 2, path.stat().st_size)
            except OSError:
                pass
            item.setToolTip(str(path))
            self.addItem(item)
            existing.add(str(path))
        self.renumber()
        if self.count() and self.currentRow() < 0:
            self.setCurrentRow(0)
        record_event("FILES_ADD_FINISH", count=self.count(), skipped=len(skipped))
        if skipped:
            QTimer.singleShot(0, lambda items=list(skipped): QMessageBox.warning(
                self, "지원하지 않는 파일", "PDF, DOC, DOCX, PNG, JPG, JPEG 파일만 추가할 수 있습니다.\n" + "\n".join(items[:5])
            ))

    def paths(self) -> list[str]:
        return [self.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.count())]


class MergeWorker(QObject):
    finished = pyqtSignal(int)
    failed = pyqtSignal(str)
    cancelled = pyqtSignal()
    password_requested = pyqtSignal(object)
    pdf_status_changed = pyqtSignal(str, str)
    progress_changed = pyqtSignal(object)

    def __init__(self, inputs: list[str], output: str, password: str | None,
                 known_passwords: tuple[str, ...] = (), page_plans: dict[str, PagePlan] | None = None,
                 control: MergeControl | None = None, options: PdfOptions | None = None):
        super().__init__()
        self.inputs, self.output, self.password = inputs, output, password
        self.known_passwords = known_passwords
        self.page_plans = dict(page_plans or {})
        self.control = control if control is not None else MergeControl()
        self.options = options or PdfOptions()

    def _request_password(self, path: Path, retry: bool) -> str | None:
        # BlockingQueuedConnection으로 GUI 스레드에서 입력을 받고 작업 스레드만 대기한다.
        request = {"path": path, "retry": retry, "password": None}
        self.password_requested.emit(request)
        return request.pop("password", None)

    @pyqtSlot()
    def run(self):
        record_event("MERGE_WORKER_START", count=len(self.inputs), encrypted=self.password is not None)
        try:
            pages = merge_documents(
                self.inputs, self.output, self.password,
                request_password=self._request_password,
                known_passwords=self.known_passwords,
                page_plans=self.page_plans,
                control=self.control,
                options=self.options,
                report_progress=self.progress_changed.emit,
                report_status=lambda path, status: self.pdf_status_changed.emit(str(path), status),
            )
        except MergeCancelled:
            record_event("MERGE_CANCELLED")
            self.cancelled.emit()
        except Exception as exc:
            log_exception("merge_worker")
            self.failed.emit(str(exc))
        else:
            record_event("MERGE_WORKER_DONE", pages=pages)
            self.finished.emit(pages)
        finally:
            self.password = None
            self.known_passwords = ()


class InstallWorker(QObject):
    finished = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, command):
        super().__init__()
        self.command = command

    def run(self):
        record_event("INSTALL_WORKER_START")
        try:
            install_libreoffice(self.command)
        except Exception as exc:
            log_exception("install_worker")
            self.failed.emit(str(exc))
        else:
            record_event("INSTALL_WORKER_DONE")
            self.finished.emit()


class PdfHelperWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        record_event("MAIN_WINDOW_INIT_START")
        self.settings = SettingsStore()
        self.setWindowTitle("PDF Helper")
        QApplication.instance().installEventFilter(self)
        self.resize(1000, 650)
        self.thread = None
        self.worker = None
        self.install_thread = None
        self.install_worker = None
        self._dependency_check_pending = False
        self._editing_pages = False
        self._merge_control: MergeControl | None = None
        self._active_merge_index: int | None = None
        self._cancel_pending = False
        self._result_location = ""
        root = QWidget()
        self.setCentralWidget(root)
        self.setAcceptDrops(True)
        outer = QVBoxLayout(root)
        self.input_panel = QWidget()
        outer.addWidget(self.input_panel, 1)
        layout = QVBoxLayout(self.input_panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(QLabel("PDF·Word·이미지 파일을 추가하세요. 목록 순서대로 합쳐집니다."))

        tools = QHBoxLayout()
        self.add_button = QToolButton()
        self.add_button.setText("파일 추가 ▾")
        self.add_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.add_button)
        for title, filter_text in (
            ("PDF 추가", "PDF (*.pdf)"),
            ("Word 추가", "Word (*.doc *.docx)"),
            ("이미지 추가", "이미지 (*.png *.jpg *.jpeg *.PNG *.JPG *.JPEG)"),
            ("PDF / Word / 이미지 한 번에 추가",
             "지원 파일 (*.pdf *.doc *.docx *.png *.jpg *.jpeg *.PDF *.DOC *.DOCX *.PNG *.JPG *.JPEG)"),
        ):
            action = QAction(title, self)
            action.triggered.connect(lambda checked=False, f=filter_text: self._choose_files(f))
            menu.addAction(action)
        self.add_button.setMenu(menu)
        tools.addWidget(self.add_button)
        paste_button = QPushButton("붙여넣기 (Ctrl+V)")
        paste_button.clicked.connect(self._paste_files)
        tools.addWidget(paste_button)
        self.remove_button = QPushButton("삭제")
        self.remove_button.clicked.connect(self._remove_selected)
        tools.addWidget(self.remove_button)
        self.up_button = QPushButton("▲ 위로")
        self.up_button.clicked.connect(lambda: self._move(-1))
        tools.addWidget(self.up_button)
        self.down_button = QPushButton("▼ 아래로")
        self.down_button.clicked.connect(lambda: self._move(1))
        tools.addWidget(self.down_button)
        self.clear_button = QPushButton("모두 삭제")
        self.clear_button.clicked.connect(lambda: self.files.clear())
        tools.addWidget(self.clear_button)
        tools.addStretch()
        self.preview_toggle = QCheckBox("미리보기")
        self.preview_toggle.setChecked(True)
        tools.addWidget(self.preview_toggle)
        layout.addLayout(tools)

        self.files = FileList()
        self.preview = PdfPreviewPanel()
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.addWidget(self.files)
        self.splitter.addWidget(self.preview)
        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([480, 480])
        self.splitter.setChildrenCollapsible(False)
        layout.addWidget(self.splitter, 1)
        self.preview_toggle.toggled.connect(self.preview.setVisible)
        self.preview.document_info.connect(self.files.set_document_info)
        self.files.currentItemChanged.connect(self._preview_selection_changed)
        self.files.model().rowsInserted.connect(self._refresh_count)
        self.files.model().rowsRemoved.connect(self._refresh_count)
        self.files.model().rowsRemoved.connect(self._schedule_preview_prune)
        self.files.model().rowsMoved.connect(self._refresh_count)
        self.count_label = QLabel("0개 파일")
        info_row = QHBoxLayout()
        info_row.addWidget(self.count_label)
        info_row.addStretch()
        self.page_edit_button = QPushButton("선택 PDF 페이지 편집")
        self.page_edit_button.setEnabled(False)
        self.page_edit_button.clicked.connect(self._edit_pages)
        info_row.addWidget(self.page_edit_button)
        layout.addLayout(info_row)
        self.files.itemDoubleClicked.connect(lambda item: self._edit_pages())

        output_row = QHBoxLayout()
        output_row.addWidget(QLabel("저장 위치"))
        self.output_field = QLineEdit()
        self.output_field.setPlaceholderText("저장할 PDF 파일 경로")
        self.output_field.editingFinished.connect(self._persist_output_directory)
        output_row.addWidget(self.output_field, 1)
        output_button = QPushButton("찾아보기")
        output_button.clicked.connect(self._select_output)
        output_row.addWidget(output_button)
        layout.addLayout(output_row)

        self.encrypt_checkbox = QCheckBox("결과 PDF 열기 비밀번호 설정 (AES-256)")
        self.encrypt_checkbox.setChecked(True)
        layout.addWidget(self.encrypt_checkbox)
        password_row = QHBoxLayout()
        self.password_field = QLineEdit()
        self.password_field.setEchoMode(QLineEdit.EchoMode.Password)
        password_row.addWidget(self.password_field, 1)
        self.generate_button = QPushButton("자동 생성")
        self.generate_button.clicked.connect(lambda: self.password_field.setText(generate_password()))
        password_row.addWidget(self.generate_button)
        self.copy_button = QPushButton("복사")
        self.copy_button.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.password_field.text()))
        password_row.addWidget(self.copy_button)
        self.show_checkbox = QCheckBox("표시")
        self.show_checkbox.toggled.connect(
            lambda enabled: self.password_field.setEchoMode(
                QLineEdit.EchoMode.Normal if enabled else QLineEdit.EchoMode.Password
            )
        )
        password_row.addWidget(self.show_checkbox)
        layout.addLayout(password_row)
        self.encrypt_checkbox.toggled.connect(self._toggle_password)
        self.generate_button.click()

        utilities = QGroupBox("PDF 부가 기능")
        utilities_layout = QVBoxLayout(utilities)
        options_row = QHBoxLayout()
        self.compress_checkbox = QCheckBox("무손실 용량 최적화")
        self.compress_checkbox.setToolTip("콘텐츠 스트림 압축 및 중복 객체 제거. 용량 감소는 보장되지 않습니다.")
        self.bookmarks_checkbox = QCheckBox("파일별 북마크")
        self.numbering_checkbox = QCheckBox("페이지 번호")
        self.numbering_checkbox.setToolTip("최종 페이지 하단 중앙에 번호를 추가합니다. 기존 내용과 겹칠 수 있습니다.")
        for checkbox in (self.compress_checkbox, self.bookmarks_checkbox, self.numbering_checkbox):
            options_row.addWidget(checkbox)
        options_row.addStretch()
        utilities_layout.addLayout(options_row)
        split_row = QHBoxLayout()
        self.split_checkbox = QCheckBox("분할 저장")
        self.split_spin = QSpinBox()
        self.split_spin.setRange(1, 100000)
        self.split_spin.setValue(10)
        self.split_spin.setSuffix(" 페이지마다")
        self.split_spin.setEnabled(False)
        self.split_checkbox.toggled.connect(self.split_spin.setEnabled)
        split_row.addWidget(self.split_checkbox)
        split_row.addWidget(self.split_spin)
        split_row.addStretch()
        utilities_layout.addLayout(split_row)
        self.split_hint = QLabel()
        self.split_hint.setWordWrap(True)
        self.split_hint.setVisible(False)
        utilities_layout.addWidget(self.split_hint)
        self.split_checkbox.toggled.connect(self._update_split_hint)
        self.output_field.textChanged.connect(self._update_split_hint)
        layout.addWidget(utilities)

        self.status_label = QLabel("준비")
        self.status_label.setWordWrap(True)
        outer.addWidget(self.status_label)
        self.merge_progress = QProgressBar()
        self.merge_progress.setFormat("%p% (파일 + 저장 단계 기준)")
        self.merge_progress.hide()
        outer.addWidget(self.merge_progress)
        action_row = QHBoxLayout()
        self.merge_button = QPushButton("PDF 저장")
        self.merge_button.clicked.connect(self._start_merge)
        action_row.addWidget(self.merge_button, 1)
        self.cancel_button = QPushButton("작업 취소")
        self.cancel_button.clicked.connect(self._cancel_merge)
        self.cancel_button.setEnabled(False)
        self.cancel_button.hide()
        action_row.addWidget(self.cancel_button)
        outer.addLayout(action_row)
        QTimer.singleShot(200, self._check_dependencies)
        record_event("MAIN_WINDOW_INIT_FINISH")

    def _show_install_guide(self, reason: str = ""):
        title, steps = installation_guide()
        message = QMessageBox(self)
        message.setIcon(QMessageBox.Icon.Information)
        message.setWindowTitle(title)
        message.setText("Word 변환용 LibreOffice 설치 방법")
        message.setInformativeText((reason + "\n\n" if reason else "") + steps
                                   + "\n\n설치하지 않아도 PDF와 이미지는 병합할 수 있습니다.")
        message.setStandardButtons(QMessageBox.StandardButton.Ok)
        message.exec()

    def _check_dependencies(self):
        if self.thread is not None or self._editing_pages:
            self._dependency_check_pending = True
            return
        record_event("DEPENDENCY_CHECK_START")
        if is_installed():
            record_event("DEPENDENCY_PRESENT")
            self.status_label.setText("PDF·Word·이미지 파일을 사용할 수 있습니다.")
            return
        command, method = install_command()
        record_event("DEPENDENCY_MISSING", automatic=command is not None)
        if command is None:
            self.status_label.setText("PDF·이미지 병합 가능 · Word 변환은 설치 필요")
            self._show_install_guide(method)
            return
        title, steps = installation_guide()
        answer = QMessageBox.question(
            self, "LibreOffice 자동 설치",
            "Word 파일을 PDF로 변환하려면 LibreOffice가 필요합니다.\n"
            f"설치 도구: {method}\n\n"
            "지금 자동 설치를 시도할까요? 관리자 인증과 인터넷 연결이 필요할 수 있습니다.\n"
            "아니요를 선택하면 수동 설치 방법을 안내합니다.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        if answer != QMessageBox.StandardButton.Yes:
            record_event("INSTALL_DECLINED")
            self.status_label.setText("PDF·이미지 병합 가능 · Word 변환은 설치 필요")
            self._show_install_guide()
            return
        record_event("INSTALL_APPROVED")
        self.status_label.setText(f"{method}로 LibreOffice 설치 중...")
        self.merge_button.setEnabled(False)
        self.install_thread = QThread(self)
        self.install_worker = InstallWorker(command)
        self.install_worker.moveToThread(self.install_thread)
        self.install_thread.started.connect(self.install_worker.run)
        self.install_worker.finished.connect(self._install_success)
        self.install_worker.failed.connect(self._install_failed)
        self.install_worker.finished.connect(self.install_thread.quit)
        self.install_worker.failed.connect(self.install_thread.quit)
        self.install_thread.finished.connect(self.install_worker.deleteLater)
        self.install_thread.finished.connect(self.install_thread.deleteLater)
        self.install_thread.finished.connect(self._clear_install_worker)
        self.install_thread.start()

    def _install_success(self):
        record_event("INSTALL_SUCCEEDED")
        self.status_label.setText("LibreOffice 설치 완료 · Word 변환 가능")
        QMessageBox.information(self, "설치 완료", "LibreOffice를 설치했습니다.")

    def _install_failed(self, reason):
        record_event("INSTALL_FAILED")
        self.status_label.setText("LibreOffice 자동 설치 실패 · PDF·이미지 병합 가능")
        self._show_install_guide("자동 설치 실패: " + reason)

    def _clear_install_worker(self):
        record_event("INSTALL_THREAD_FINISHED")
        self.merge_button.setEnabled(True)
        self.install_thread = None
        self.install_worker = None

    def _preview_selection_changed(self, current, previous):
        path = current.data(Qt.ItemDataRole.UserRole) if current is not None else None
        self.preview.set_document(path)
        self.page_edit_button.setEnabled(bool(path and Path(path).suffix.lower() == ".pdf"))

    def _edit_pages(self):
        if self.thread is not None or self.install_thread is not None or self._editing_pages:
            return
        item = self.files.currentItem()
        if item is None:
            return
        path = item.data(Qt.ItemDataRole.UserRole)
        if Path(path).suffix.lower() != ".pdf":
            return
        known = self.preview.known_passwords([path])
        try:
            dialog = PageEditorDialog(path, self.files.page_plan(item),
                                      known[0] if known else None, self)
        except OSError:
            QMessageBox.warning(self, "페이지 편집", "원본 PDF를 열 수 없습니다.")
            return
        self._editing_pages = True
        self.preview.suspend("페이지 편집 중")
        try:
            if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_plan is not None:
                self.files.set_page_plan(item, dialog.result_plan)
                for password in dialog.preview.known_passwords([path]):
                    self.preview.remember_password(path, password)
                self.status_label.setText(f"페이지 편집 적용 · {len(dialog.result_plan.pages)}페이지 병합 예정")
        finally:
            dialog.preview.clear_passwords()
            dialog.deleteLater()
            self._editing_pages = False
            self.preview.resume()
            if self._dependency_check_pending:
                self._dependency_check_pending = False
                QTimer.singleShot(0, self._check_dependencies)

    def _schedule_preview_prune(self, *args):
        # 행 이동 도중의 삭제/삽입은 실제 파일 삭제와 구분한다.
        QTimer.singleShot(0, self._prune_preview)

    def _prune_preview(self):
        self.preview.prune_passwords(self.files.paths())

    def _refresh_count(self, *args):
        record_event("FILES_MODEL_CHANGED", count=self.files.count())
        self.files.renumber()
        self.count_label.setText(f"{self.files.count()}개 파일")

    def _choose_files(self, filter_text: str):
        record_event("OPEN_FILE_DIALOG_START")
        paths, _ = QFileDialog.getOpenFileNames(
            self, "병합할 파일 선택", self.settings.last_input_directory, filter_text,
            options=QFileDialog.Option.DontUseNativeDialog
        )
        record_event("OPEN_FILE_DIALOG_DONE", count=len(paths))
        if paths:
            saved = self.settings.update_input_path(paths[0])
            record_event("INPUT_DIRECTORY_SETTINGS_UPDATED", success=saved)
        self.files.add_paths(paths)
        if paths and not self.output_field.text():
            first = Path(paths[0])
            directory = self.settings.last_output_directory
            self.output_field.setText(str(Path(directory or first.parent) / (first.stem + "_merged.pdf")))

    def eventFilter(self, watched, qt_event):
        """클립보드 파일이 있을 때만 Ctrl+V를 가로채고 텍스트 편집은 유지한다."""
        kind = qt_event.type()
        if kind not in (QEvent.Type.KeyPress, QEvent.Type.DragEnter, QEvent.Type.Drop):
            return super().eventFilter(watched, qt_event)
        # 다른 창/대화상자의 입력을 방해하지 않는다.
        if self.isActiveWindow() and (watched is self or
                                     isinstance(watched, QWidget) and self.isAncestorOf(watched)):
            if kind in (QEvent.Type.DragEnter, QEvent.Type.Drop):
                if watched is self or watched is self.files or watched is self.files.viewport():
                    record_event("QT_EVENT_PROBE", kind=kind.name,
                                 widget=type(watched).__name__,
                                 formats=",".join(qt_event.mimeData().formats())[:160])
            elif (qt_event.key() == Qt.Key.Key_V
                  and qt_event.modifiers() == Qt.KeyboardModifier.ControlModifier
                  and not isinstance(watched, QLineEdit)
                  and not isinstance(QApplication.focusWidget(), QLineEdit)):
                mime = QApplication.clipboard().mimeData()
                if mime is not None and FileList.extract_paths(mime):
                    record_event("CTRL_V_FILES")
                    self._paste_files()
                    return True
        return super().eventFilter(watched, qt_event)

    def closeEvent(self, event):
        # 암호 입력 대기 중 작업 스레드가 파괴되는 것을 방지한다.
        if self.thread is not None or self.install_thread is not None:
            event.ignore()
            return
        self.preview.clear_passwords()
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().closeEvent(event)

    def _paste_files(self):
        mime = QApplication.clipboard().mimeData()
        paths = FileList.extract_paths(mime) if mime is not None else None
        record_event("PASTE_FILES", count=len(paths or []), formats=",".join(mime.formats())[:200] if mime else "none")
        if paths:
            self.files.add_paths(paths)
        else:
            QMessageBox.information(self, "클립보드", "복사된 PDF/Word/이미지 파일 경로가 없습니다. 파일 추가 메뉴를 사용하세요.")

    def dragEnterEvent(self, event):
        paths = FileList.extract_paths(event.mimeData())
        record_event("WINDOW_DRAG_ENTER", has_urls=event.mimeData().hasUrls(), count=len(paths or []))
        if paths:
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if FileList.extract_paths(event.mimeData()):
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dropEvent(self, event):
        paths = FileList.extract_paths(event.mimeData())
        record_event("WINDOW_DROP", count=len(paths or []))
        if paths:
            event.acceptProposedAction()
            QTimer.singleShot(0, lambda selected=list(paths): self.files.add_paths(selected))
        else:
            super().dropEvent(event)

    def _remove_selected(self):
        record_event("REMOVE_SELECTED", count=len(self.files.selectedItems()))
        for item in reversed(self.files.selectedItems()):
            self.files.takeItem(self.files.row(item))
        self.files.renumber()

    def _move(self, delta: int):
        record_event("MOVE_SELECTED", direction=delta, count=len(self.files.selectedItems()))
        indexes = sorted((self.files.row(item) for item in self.files.selectedItems()), reverse=delta > 0)
        for index in indexes:
            target = index + delta
            if 0 <= target < self.files.count():
                item = self.files.takeItem(index)
                self.files.insertItem(target, item)
                item.setSelected(True)
                self.files.setCurrentItem(item)
        self.files.renumber()

    def _select_output(self):
        record_event("SAVE_DIALOG_START")
        initial = self.output_field.text().strip()
        if not initial:
            initial = str(Path(self.settings.last_output_directory) / "merged.pdf") if self.settings.last_output_directory else "merged.pdf"
        path, _ = QFileDialog.getSaveFileName(
            self, "결과 PDF 저장", initial, "PDF (*.pdf)",
            options=QFileDialog.Option.DontUseNativeDialog
        )
        record_event("SAVE_DIALOG_DONE", selected=bool(path))
        if path:
            self.output_field.setText(path if path.lower().endswith(".pdf") else path + ".pdf")
            self._persist_output_directory()

    def _persist_output_directory(self):
        value = self.output_field.text().strip()
        if value:
            saved = self.settings.update_output_path(value)
            record_event("OUTPUT_DIRECTORY_SETTINGS_UPDATED", success=saved)

    def _toggle_password(self, enabled):
        for item in (self.password_field, self.generate_button, self.copy_button, self.show_checkbox):
            item.setEnabled(enabled)

    @pyqtSlot(object)
    def _request_input_password(self, request):
        if self._merge_control is not None and self._merge_control.cancelled:
            request["password"] = None
            return
        path = request["path"]
        prefix = "비밀번호가 올바르지 않습니다. 다시 입력하세요.\n\n" if request["retry"] else ""
        password, accepted = QInputDialog.getText(
            self, "입력 PDF 비밀번호",
            prefix + f"{path.name}\n기존 PDF의 열람 비밀번호를 입력하세요.",
            QLineEdit.EchoMode.Password,
        )
        request["password"] = password if accepted else None

    def _update_split_hint(self, *args):
        enabled = self.split_checkbox.isChecked()
        self.split_hint.setVisible(enabled)
        output = self.output_field.text().strip()
        if enabled:
            folder = str(split_destination(output)) if output else "저장 경로의 파일명_split 폴더"
            self.split_hint.setText(f"분할 결과: {folder} / part_0001.pdf … (기존 폴더 덮어쓰기 없음)")

    def _pdf_options(self) -> PdfOptions:
        return PdfOptions(
            compress=self.compress_checkbox.isChecked(),
            bookmarks=self.bookmarks_checkbox.isChecked(),
            page_numbers=self.numbering_checkbox.isChecked(),
            split_every=self.split_spin.value() if self.split_checkbox.isChecked() else 0,
        )

    def _start_merge(self):
        if self.thread is not None or self.install_thread is not None:
            return
        record_event("MERGE_BUTTON_CLICKED")
        paths = self.files.paths()
        output = self.output_field.text().strip()
        if not paths or not output:
            QMessageBox.warning(self, "입력 확인", "하나 이상의 문서와 저장 위치를 설정하세요.")
            return
        self._persist_output_directory()
        password = self.password_field.text() if self.encrypt_checkbox.isChecked() else None
        if password is not None and not password:
            QMessageBox.warning(self, "비밀번호 확인", "비밀번호를 입력하거나 자동 생성하세요.")
            return
        options = self._pdf_options()
        location = split_destination(output) if options.split_every else Path(output).expanduser().resolve()
        if options.split_every and (location.exists() or location.is_symlink()):
            QMessageBox.warning(self, "분할 저장", "분할 결과 폴더가 이미 있습니다. 다른 저장 파일명을 지정하세요.")
            return
        if not options.split_every and location.exists():
            answer = QMessageBox.question(self, "덮어쓰기", "결과 파일이 이미 있습니다. 덮어쓸까요?")
            if answer != QMessageBox.StandardButton.Yes:
                return
        self._result_location = str(location)
        record_event("MERGE_PREPARED", count=len(paths), encrypted=password is not None)
        self.files.reset_pdf_statuses()
        self.files.reset_merge_states()
        known_passwords = self.preview.known_passwords(paths)
        self.preview.suspend()
        self.input_panel.setEnabled(False)
        self.merge_button.setEnabled(False)
        self.setAcceptDrops(False)
        self._merge_control = MergeControl()
        self._active_merge_index = None
        self._cancel_pending = False
        self.merge_progress.setRange(0, len(paths) + 1)
        self.merge_progress.setValue(0)
        self.merge_progress.show()
        self.cancel_button.setEnabled(True)
        self.cancel_button.show()
        self.status_label.setText(f"0/{len(paths)}개 파일 처리 · 입력 확인 중")
        self.thread = QThread(self)
        self.worker = MergeWorker(paths, output, password, known_passwords, self.files.page_plans(),
                                  self._merge_control, options)
        self.worker.moveToThread(self.thread)
        self.worker.password_requested.connect(
            self._request_input_password, Qt.ConnectionType.BlockingQueuedConnection
        )
        self.worker.pdf_status_changed.connect(self.files.set_pdf_status)
        self.worker.progress_changed.connect(self._merge_progress_changed)
        self.thread.started.connect(self.worker.run)
        self.worker.finished.connect(self._success)
        self.worker.failed.connect(self._failure)
        self.worker.cancelled.connect(self._cancelled)
        self.worker.finished.connect(self.thread.quit)
        self.worker.failed.connect(self.thread.quit)
        self.worker.cancelled.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.finished.connect(self.thread.deleteLater)
        self.thread.finished.connect(self._clear_worker)
        self.thread.start()

    @pyqtSlot(object)
    def _merge_progress_changed(self, progress: MergeProgress):
        phase = progress.phase
        states = {
            "converting": "Word 변환 중",
            "converting_image": "이미지 PDF 변환 중",
            "reading": "PDF 읽는 중",
            "password": "비밀번호 입력 대기",
            "appending": "페이지 병합 중",
            "file_done": "처리 완료",
        }
        if progress.index is not None and phase in states:
            self.files.set_merge_state(progress.index, states[phase])
            self._active_merge_index = None if phase == "file_done" else progress.index
        self.merge_progress.setValue(progress.total + 1 if phase == "done" else progress.completed)
        if phase in ("committing", "done"):
            self.cancel_button.setEnabled(False)
        if self._cancel_pending:
            return
        detail = {
            "validating": "입력 확인 중",
            "converting": "Word 변환 중",
            "converting_image": "이미지 PDF 변환 중",
            "reading": "PDF 읽는 중",
            "password": "비밀번호 입력 대기",
            "appending": "페이지 병합 중",
            "file_done": "파일 처리 완료",
            "numbering": "페이지 번호 삽입 중",
            "compressing": "PDF 용량 최적화 중",
            "splitting": "분할 PDF 작성 중",
            "encrypting": "결과 PDF 암호화 중",
            "writing": "임시 PDF 저장 중",
            "committing": "최종 파일 교체 중 (취소 불가)",
            "done": "저장 완료",
        }.get(phase, phase)
        name = f" · {progress.source.name}" if progress.source else ""
        self.status_label.setText(
            f"{progress.completed}/{progress.total}개 파일 처리 · {progress.pages}페이지 · {detail}{name}"
        )

    def _cancel_merge(self):
        if self._merge_control is None or self._cancel_pending:
            return
        self.cancel_button.setEnabled(False)
        if self._merge_control.request_cancel():
            self._cancel_pending = True
            record_event("MERGE_CANCEL_REQUESTED")
            self.status_label.setText("작업 취소 요청 · 현재 처리 단계가 안전하게 끝나기를 기다리는 중...")
        else:
            self.status_label.setText("최종 파일 교체가 시작되어 취소할 수 없습니다.")

    def _clear_worker(self):
        record_event("MERGE_THREAD_FINISHED")
        self.input_panel.setEnabled(True)
        self.merge_button.setEnabled(True)
        self.cancel_button.setEnabled(False)
        self.cancel_button.hide()
        self._merge_control = None
        self._cancel_pending = False
        self._active_merge_index = None
        self.preview.resume()
        self.setAcceptDrops(True)
        self.thread = None
        self.worker = None
        if self._dependency_check_pending:
            self._dependency_check_pending = False
            QTimer.singleShot(0, self._check_dependencies)

    def _cancelled(self):
        self.cancel_button.setEnabled(False)
        self.files.finish_merge_states(self._active_merge_index, "취소")
        self.status_label.setText("PDF 병합 취소 · 기존 결과 파일은 변경하지 않았습니다.")

    def _success(self, pages):
        record_event("MERGE_SUCCEEDED", pages=pages)
        self.cancel_button.setEnabled(False)
        self.merge_progress.setValue(self.merge_progress.maximum())
        self.status_label.setText(f"완료: {pages}페이지를 저장했습니다.")
        location = self._result_location
        QTimer.singleShot(0, lambda: QMessageBox.information(self, "완료", f"{pages}페이지 PDF 저장 완료\n{location}"))

    def _failure(self, reason):
        record_event("MERGE_FAILED")
        self.cancel_button.setEnabled(False)
        self.files.finish_merge_states(self._active_merge_index, "실패")
        self.status_label.setText("실패: " + reason)
        QTimer.singleShot(0, lambda detail=reason: QMessageBox.critical(self, "병합 실패", detail))
