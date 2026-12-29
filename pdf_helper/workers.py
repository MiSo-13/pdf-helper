"""GUI 스레드와 분리된 PDF 병합 및 LibreOffice 설치 작업."""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot

from .service import MergeCancelled, merge_documents
from .dependencies import install_libreoffice
from .diagnostics import event as record_event, log_exception
from .page_plan import PagePlan
from .merge_control import MergeControl
from .pdf_utilities import PdfOptions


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
