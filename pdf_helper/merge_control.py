"""병합 진행 이벤트 및 스레드 안전 협력적 취소 제어."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from threading import Lock


class MergeCancelled(Exception):
    """사용자가 병합 또는 입력 암호 요청을 취소했다."""


@dataclass(frozen=True)
class MergeProgress:
    phase: str
    completed: int
    total: int
    pages: int = 0
    index: int | None = None
    source: Path | None = None


class MergeControl:
    """취소 요청과 최종 파일 교체 시작을 상호 배타적으로 결정한다."""

    def __init__(self):
        self._lock = Lock()
        self._cancelled = False
        self._committing = False

    def request_cancel(self) -> bool:
        with self._lock:
            if self._committing:
                return False
            self._cancelled = True
            return True

    @property
    def cancelled(self) -> bool:
        with self._lock:
            return self._cancelled

    def checkpoint(self) -> None:
        if self.cancelled:
            raise MergeCancelled("사용자가 PDF 병합을 취소했습니다.")

    def begin_commit(self) -> None:
        """이 시점 이후 취소를 받지 않는다. os.replace는 중단하지 않는다."""
        with self._lock:
            if self._cancelled:
                raise MergeCancelled("사용자가 PDF 병합을 취소했습니다.")
            self._committing = True
