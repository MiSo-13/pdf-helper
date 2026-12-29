"""파일 목록, 입력 MIME, 순서 및 페이지 계획 관리."""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem, QMessageBox

from .service import SUPPORTED_SUFFIXES
from .diagnostics import event as record_event
from .diagnostics import log_exception
from .preview import format_file_size
from .page_plan import PagePlan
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
