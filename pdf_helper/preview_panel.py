"""선택된 PDF 한 페이지를 비동기로 표시하는 접이식 미리보기 영역."""
from __future__ import annotations

from pathlib import Path
from PyQt6.QtCore import QEvent, QObject, QRunnable, QThreadPool, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QImage, QPixmap, QTransform
from PyQt6.QtWidgets import (
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from .preview import PreviewPasswordRequired, PreviewPage, format_file_size, render_pdf_page, render_image_page
from .image_conversion import IMAGE_SUFFIXES

PREVIEW_SUFFIXES = IMAGE_SUFFIXES | {".pdf"}


class _PreviewSignals(QObject):
    completed = pyqtSignal(int, object, str)


class _PreviewTask(QRunnable):
    def __init__(self, request_id: int, path: str, index: int, password: str | None):
        super().__init__()
        self.request_id, self.path, self.index = request_id, path, index
        self.password = password
        self.signals = _PreviewSignals()

    def run(self):
        try:
            if Path(self.path).suffix.lower() in IMAGE_SUFFIXES:
                result = render_image_page(self.path)
            else:
                result = render_pdf_page(self.path, self.index, self.password)
        except PreviewPasswordRequired:
            self.signals.completed.emit(self.request_id, None, "password")
        except Exception:
            # 미리보기 오류는 병합을 막지 않으며 암호/문서 내용은 로그에 기록하지 않는다.
            self.signals.completed.emit(self.request_id, None, "error")
        else:
            self.signals.completed.emit(self.request_id, result, "")
        finally:
            self.password = None


class PdfPreviewPanel(QWidget):
    document_info = pyqtSignal(str, int, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._path: str | None = None
        self._index = 0
        self._count = 0
        self._zoom = 1.0
        self._display_rotation = 0
        self._image = QImage()
        self._passwords: dict[str, str] = {}
        self._candidate: str | None = None
        self._request_id = 0
        self._active = False
        self._pending = False
        self._suspended = False
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(120)
        self._debounce.timeout.connect(self._launch)

        layout = QVBoxLayout(self)
        self.info = QLabel("PDF 또는 이미지 파일을 선택하세요.")
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        self.scroll = QScrollArea()
        self.scroll.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidgetResizable(False)
        self.scroll.viewport().installEventFilter(self)
        self.canvas = QLabel()
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidget(self.canvas)
        layout.addWidget(self.scroll, 1)

        nav = QHBoxLayout()
        self.previous = QPushButton("◀")
        self.previous.clicked.connect(lambda: self._navigate(-1))
        nav.addWidget(self.previous)
        self.page_label = QLabel("— / —")
        self.page_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nav.addWidget(self.page_label, 1)
        self.next = QPushButton("▶")
        self.next.clicked.connect(lambda: self._navigate(1))
        nav.addWidget(self.next)
        layout.addLayout(nav)

        zoom = QHBoxLayout()
        self.smaller = QPushButton("−")
        self.smaller.clicked.connect(lambda: self._change_zoom(1 / 1.25))
        zoom.addWidget(self.smaller)
        self.fit = QPushButton("화면 맞춤")
        self.fit.clicked.connect(self._fit)
        zoom.addWidget(self.fit)
        self.larger = QPushButton("+")
        self.larger.clicked.connect(lambda: self._change_zoom(1.25))
        zoom.addWidget(self.larger)
        layout.addLayout(zoom)
        self.unlock = QPushButton("비밀번호 입력")
        self.unlock.clicked.connect(self._unlock)
        self.unlock.hide()
        layout.addWidget(self.unlock)
        self._update_controls()

    def set_document(self, path: str | None, password: str | None = None):
        if path == self._path:
            return
        self._invalidate()
        self._path = path
        self._index = self._count = 0
        self._zoom = 1.0
        self._display_rotation = 0
        self._candidate = (password or self._passwords.get(path)) if path else None
        self._clear_image()
        self.unlock.hide()
        if not path:
            self.info.setText("PDF 또는 이미지 파일을 선택하세요.")
        elif Path(path).suffix.lower() not in PREVIEW_SUFFIXES:
            self.info.setText("Word 문서 미리보기는 아직 지원하지 않습니다.")
        else:
            self._schedule()
        self._update_controls()

    def prune_passwords(self, paths: list[str]):
        allowed = set(paths)
        self._passwords = {path: value for path, value in self._passwords.items() if path in allowed}
        if self._path not in allowed:
            self.set_document(None)

    def known_passwords(self, paths: list[str]) -> tuple[str, ...]:
        return tuple(dict.fromkeys(self._passwords[path] for path in paths if path in self._passwords))

    def remember_password(self, path: str, password: str):
        """다른 미리보기에서 실제로 검증한 암호만 전달받는다."""
        if not password:
            return
        self._passwords[path] = password
        if self._path == path and self._candidate != password:
            self._candidate = password
            self._schedule()

    def show_page(self, index: int, rotation: int = 0):
        """원본 페이지를 선택하고 표시할 때만 편집 회전을 추가한다."""
        if not 0 <= index < self._count:
            return
        self._display_rotation = rotation % 360
        if index != self._index:
            self._index = index
            self._clear_image()
            self._schedule()
        else:
            self._update_display()
        self._update_controls()

    def clear_passwords(self):
        self._passwords.clear()
        self._candidate = None
        self._invalidate()
        self._count = 0
        self._clear_image()
        self.unlock.hide()
        self._update_controls()

    def suspend(self, message: str = "PDF 병합 중"):
        self._suspended = True
        self._invalidate()
        self._clear_image()
        self.unlock.hide()
        self.info.setText(message)
        self._update_controls()

    def resume(self):
        self._suspended = False
        if self._path and Path(self._path).suffix.lower() in PREVIEW_SUFFIXES:
            self._schedule()
        else:
            self.info.setText("PDF 또는 이미지 파일을 선택하세요." if not self._path else
                              "Word 문서 미리보기는 아직 지원하지 않습니다.")

    def _invalidate(self):
        self._request_id += 1
        self._pending = False
        self._debounce.stop()

    def _schedule(self):
        if not self._path or Path(self._path).suffix.lower() not in PREVIEW_SUFFIXES:
            return
        self._request_id += 1
        self._pending = True
        self.unlock.hide()
        self.info.setText("미리보기 불러오는 중...")
        if self.isVisible() and not self._suspended:
            self._debounce.start()

    def _launch(self):
        if self._active or not self._pending or not self.isVisible() or self._suspended:
            return
        self._pending = False
        self._active = True
        task = _PreviewTask(self._request_id, self._path, self._index, self._candidate)
        task.signals.completed.connect(self._completed, Qt.ConnectionType.QueuedConnection)
        QThreadPool.globalInstance().start(task)

    @pyqtSlot(int, object, str)
    def _completed(self, request_id: int, result: PreviewPage | None, error: str):
        self._active = False
        if request_id == self._request_id and self.isVisible() and not self._suspended:
            if error == "password":
                wrong = self._candidate is not None
                self._passwords.pop(self._path, None)
                self._candidate = None
                self._count = 0
                self._clear_image()
                self.info.setText("비밀번호가 올바르지 않습니다." if wrong else "PDF 열람 비밀번호가 필요합니다.")
                self.unlock.show()
                self.document_info.emit(self._path, 0, "비밀번호 필요")
            elif error or result is None:
                self._count = 0
                self._clear_image()
                self.info.setText("미리보기를 표시할 수 없습니다. PDF 병합은 계속 사용할 수 있습니다.")
            else:
                self._count = result.page_count
                self._index = result.page_index
                if self._candidate:
                    self._passwords[self._path] = self._candidate
                self._image = QImage(result.pixels, result.width, result.height, result.stride,
                                     QImage.Format.Format_RGB888).copy()
                if result.image_size is not None:
                    width, height = result.image_size
                    self.info.setText(
                        f"{Path(self._path).name}\n{width} × {height}px · A4 1페이지 · {format_file_size(result.size_bytes)}"
                    )
                    self.document_info.emit(self._path, 1, "이미지")
                else:
                    self.info.setText(f"{Path(self._path).name}\n{result.page_count}페이지 · {format_file_size(result.size_bytes)}")
                    self.document_info.emit(self._path, result.page_count,
                                            "암호 확인 완료" if self._candidate else "열람 가능")
                self._update_display()
            self._update_controls()
        if self._pending and self.isVisible() and not self._suspended:
            self._debounce.start()

    def _unlock(self):
        if not self._path:
            return
        password, accepted = QInputDialog.getText(
            self, "미리보기 비밀번호", f"{Path(self._path).name}\n기존 PDF의 열람 비밀번호를 입력하세요.",
            QLineEdit.EchoMode.Password,
        )
        if accepted:
            self._candidate = password
            self._schedule()

    def _navigate(self, delta: int):
        target = self._index + delta
        if 0 <= target < self._count:
            self._index = target
            self._clear_image()
            self._schedule()
            self._update_controls()

    def _change_zoom(self, factor: float):
        self._zoom = max(0.5, min(3.0, self._zoom * factor))
        self._update_display()
        self._update_controls()

    def _fit(self):
        self._zoom = 1.0
        self._update_display()
        self._update_controls()

    def _clear_image(self):
        self._image = QImage()
        self.canvas.clear()
        self.canvas.resize(1, 1)

    def _update_display(self):
        if self._image.isNull():
            return
        viewport = self.scroll.viewport().size()
        image = self._image
        if self._display_rotation:
            image = image.transformed(QTransform().rotate(self._display_rotation))
        scale = min(max(1, viewport.width() - 8) / image.width(),
                    max(1, viewport.height() - 8) / image.height()) * self._zoom
        width = max(1, min(2400, round(image.width() * scale)))
        height = max(1, min(2400, round(image.height() * scale)))
        pixmap = QPixmap.fromImage(image).scaled(
            width, height, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
        self.canvas.setPixmap(pixmap)
        self.canvas.resize(pixmap.size())

    def _update_controls(self):
        self.page_label.setText(f"{self._index + 1} / {self._count}" if self._count else "— / —")
        self.previous.setEnabled(self._index > 0 and not self._suspended)
        self.next.setEnabled(self._index + 1 < self._count and not self._suspended)
        for button in (self.smaller, self.fit, self.larger):
            button.setEnabled(not self._image.isNull() and not self._suspended)
        self.fit.setText(f"맞춤 {round(self._zoom * 100)}%")

    def eventFilter(self, watched, event):
        if watched is self.scroll.viewport() and event.type() == QEvent.Type.Resize:
            self._update_display()
        return super().eventFilter(watched, event)

    def showEvent(self, event):
        super().showEvent(event)
        if self._path and not self._suspended:
            self._schedule()

    def hideEvent(self, event):
        self._invalidate()
        self._clear_image()
        self._update_controls()
        super().hideEvent(event)
