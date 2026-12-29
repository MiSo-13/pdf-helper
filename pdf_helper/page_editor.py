"""원본 PDF의 페이지 선택·삭제·회전·순서 변경 대화상자."""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import QAbstractListModel, QModelIndex, Qt
from PyQt6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
    QLineEdit, QListView, QPushButton, QSplitter, QVBoxLayout, QWidget,
)

from .page_plan import PagePlan, file_signature
from .preview_panel import PdfPreviewPanel


class PageListModel(QAbstractListModel):
    """페이지 번호만 보관하고 썸네일은 선택된 한 장만 렌더링한다."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.plan: PagePlan | None = None

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() or self.plan is None else len(self.plan.pages)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not self.plan or not 0 <= index.row() < len(self.plan.pages):
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            page = self.plan.pages[index.row()]
            suffix = f" · +{page.rotation}°" if page.rotation else ""
            return f"{index.row() + 1}.  원본 {page.index + 1}페이지{suffix}"
        return None

    def set_plan(self, plan: PagePlan):
        self.beginResetModel()
        self.plan = plan
        self.endResetModel()


class PageEditorDialog(QDialog):
    def __init__(self, path: str, plan: PagePlan | None = None,
                 password: str | None = None, parent=None):
        super().__init__(parent)
        self.path = path
        self.signature = file_signature(path)
        self._previous = plan
        self.plan: PagePlan | None = None
        self.result_plan: PagePlan | None = None
        self._invalidated = False
        self.setWindowTitle(f"페이지 편집 - {Path(path).name}")
        self.resize(840, 560)

        layout = QVBoxLayout(self)
        self.summary = QLabel("원본 PDF를 확인하는 중...")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter, 1)
        left = QWidget()
        controls = QVBoxLayout(left)
        self.model = PageListModel(self)
        self.pages = QListView()
        self.pages.setModel(self.model)
        self.pages.setUniformItemSizes(True)
        self.pages.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        controls.addWidget(QLabel("병합 순서 (Ctrl/Shift로 여러 페이지 선택)"))
        controls.addWidget(self.pages, 1)

        row = QHBoxLayout()
        self.up = QPushButton("▲ 위로")
        self.down = QPushButton("▼ 아래로")
        self.up.clicked.connect(lambda: self._move(-1))
        self.down.clicked.connect(lambda: self._move(1))
        row.addWidget(self.up)
        row.addWidget(self.down)
        controls.addLayout(row)
        row = QHBoxLayout()
        self.rotate_left = QPushButton("↶ 90°")
        self.rotate_right = QPushButton("↷ 90°")
        self.delete = QPushButton("선택 제외")
        self.rotate_left.clicked.connect(lambda: self._rotate(-90))
        self.rotate_right.clicked.connect(lambda: self._rotate(90))
        self.delete.clicked.connect(self._delete)
        for button in (self.rotate_left, self.rotate_right, self.delete):
            row.addWidget(button)
        controls.addLayout(row)
        self.range_input = QLineEdit()
        self.range_input.setPlaceholderText("예: 1-3, 5, 8-6")
        controls.addWidget(QLabel("원본 페이지 범위 (현재 목록을 대체)"))
        row = QHBoxLayout()
        row.addWidget(self.range_input, 1)
        self.range_button = QPushButton("범위 적용")
        self.range_button.clicked.connect(self._apply_range)
        row.addWidget(self.range_button)
        controls.addLayout(row)
        self.reset = QPushButton("전체 페이지 복원")
        self.reset.clicked.connect(self._reset)
        controls.addWidget(self.reset)
        self.message = QLabel()
        self.message.setWordWrap(True)
        controls.addWidget(self.message)
        splitter.addWidget(left)

        self.preview = PdfPreviewPanel()
        self.preview.previous.hide()
        self.preview.next.hide()
        self.preview.document_info.connect(self._document_loaded)
        splitter.addWidget(self.preview)
        splitter.setSizes([350, 450])
        splitter.setChildrenCollapsible(False)
        self.pages.selectionModel().currentChanged.connect(self._selection_changed)
        self.pages.selectionModel().selectionChanged.connect(self._update_buttons)

        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("편집 적용")
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setAutoDefault(False)
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("취소")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addWidget(self.buttons)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.range_input.returnPressed.connect(self._apply_range)
        self._update_buttons()
        self.preview.set_document(path, password)

    def _document_loaded(self, path: str, count: int, status: str):
        if path != self.path or count <= 0:
            return
        if self.plan is not None:
            if count != self.plan.source_count:
                self._invalidated = True
                self.message.setText("원본 PDF가 변경되었습니다. 편집창을 다시 열어 주세요.")
                self._update_buttons()
            return
        if self._previous and self._previous.source_count == count and self._previous.signature == self.signature:
            plan = self._previous
        else:
            plan = PagePlan.original(count, self.signature)
            if self._previous:
                self.message.setText("원본이 변경되어 이전 편집을 불러오지 않았습니다.")
        self._set_plan(plan, 0)

    def _selected_rows(self) -> list[int]:
        return sorted(index.row() for index in self.pages.selectionModel().selectedIndexes())

    def _set_plan(self, plan: PagePlan, row: int = 0):
        self.plan = plan
        self.model.set_plan(plan)
        self.summary.setText(f"원본 {plan.source_count}페이지 · 병합 {len(plan.pages)}페이지 (원본 파일은 변경하지 않음)")
        row = min(max(0, row), len(plan.pages) - 1)
        self.pages.setCurrentIndex(self.model.index(row, 0))
        self._selection_changed(self.pages.currentIndex())
        self._update_buttons()

    def _selection_changed(self, current, previous=None):
        if self.plan and current.isValid() and 0 <= current.row() < len(self.plan.pages):
            page = self.plan.pages[current.row()]
            self.preview.show_page(page.index, page.rotation)
        self._update_buttons()

    def _update_buttons(self, *args):
        ready = self.plan is not None and not self._invalidated
        rows = self._selected_rows()
        count = len(self.plan.pages) if self.plan else 0
        self.up.setEnabled(ready and len(rows) == 1 and rows[0] > 0)
        self.down.setEnabled(ready and len(rows) == 1 and rows[0] < count - 1)
        self.rotate_left.setEnabled(ready and bool(rows))
        self.rotate_right.setEnabled(ready and bool(rows))
        self.delete.setEnabled(ready and 0 < len(rows) < count)
        for widget in (self.range_input, self.range_button, self.reset):
            widget.setEnabled(ready)
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(ready)

    def _move(self, delta: int):
        rows = self._selected_rows()
        if self.plan and len(rows) == 1:
            row = rows[0]
            self._set_plan(self.plan.move(row, delta), row + delta)

    def _rotate(self, delta: int):
        if self.plan:
            rows = self._selected_rows()
            if rows:
                self._set_plan(self.plan.rotate(rows, delta), rows[0])

    def _delete(self):
        rows = self._selected_rows()
        if self.plan and 0 < len(rows) < len(self.plan.pages):
            self._set_plan(self.plan.delete(rows), rows[0])

    def _apply_range(self):
        if not self.plan or self._invalidated:
            return
        try:
            plan = self.plan.select_range(self.range_input.text())
        except ValueError as exc:
            self.message.setText(str(exc))
            return
        self.message.clear()
        self._set_plan(plan)

    def _reset(self):
        if self.plan and not self._invalidated:
            self.message.clear()
            self.range_input.clear()
            self._set_plan(PagePlan.original(self.plan.source_count, self.signature))

    def accept(self):
        if self.plan is None or self._invalidated:
            return
        try:
            unchanged = file_signature(self.path) == self.signature
        except OSError:
            unchanged = False
        if not unchanged:
            self.message.setText("원본 PDF가 변경되었습니다. 편집창을 다시 열어 주세요.")
            self._invalidated = True
            self._update_buttons()
            return
        self.result_plan = self.plan
        super().accept()
