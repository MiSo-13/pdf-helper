"""원본 파일에 쓰지 않는 PDF 페이지 편집 계획."""
from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
import re


def file_signature(path: str | Path) -> tuple[int, int]:
    stat = Path(path).stat()
    return stat.st_size, stat.st_mtime_ns


@dataclass(frozen=True)
class PageEdit:
    index: int  # 원본의 0-based 페이지 번호
    rotation: int = 0  # 원본 회전에 추가하는 시계 방향 각도

    def __post_init__(self):
        if type(self.index) is not int or self.index < 0:
            raise ValueError("원본 페이지 번호가 올바르지 않습니다.")
        if self.rotation not in (0, 90, 180, 270):
            raise ValueError("페이지 회전은 90도 단위여야 합니다.")


@dataclass(frozen=True)
class PagePlan:
    source_count: int
    signature: tuple[int, int]
    pages: tuple[PageEdit, ...]

    def __post_init__(self):
        if self.source_count < 1 or not self.pages:
            raise ValueError("최소 한 페이지를 유지해야 합니다.")
        indices = [page.index for page in self.pages]
        if max(indices) >= self.source_count or len(set(indices)) != len(indices):
            raise ValueError("페이지 범위 또는 중복 페이지를 확인하세요.")

    @classmethod
    def original(cls, count: int, signature: tuple[int, int]) -> PagePlan:
        return cls(count, signature, tuple(PageEdit(i) for i in range(count)))

    @property
    def is_original(self) -> bool:
        return len(self.pages) == self.source_count and all(
            p.index == i and p.rotation == 0 for i, p in enumerate(self.pages)
        )

    def select_range(self, text: str) -> PagePlan:
        rotations = {page.index: page.rotation for page in self.pages}
        return replace(self, pages=tuple(PageEdit(i, rotations.get(i, 0))
                                         for i in parse_page_range(text, self.source_count)))

    def delete(self, rows: list[int]) -> PagePlan:
        removed = set(rows)
        return replace(self, pages=tuple(p for i, p in enumerate(self.pages) if i not in removed))

    def rotate(self, rows: list[int], delta: int) -> PagePlan:
        selected = set(rows)
        return replace(self, pages=tuple(
            replace(p, rotation=(p.rotation + delta) % 360) if i in selected else p
            for i, p in enumerate(self.pages)
        ))

    def move(self, row: int, delta: int) -> PagePlan:
        target = row + delta
        if not 0 <= row < len(self.pages) or not 0 <= target < len(self.pages):
            return self
        pages = list(self.pages)
        pages[row], pages[target] = pages[target], pages[row]
        return replace(self, pages=tuple(pages))

    def to_data(self) -> list:
        # QVariantList/기본 타입만 사용해 Qt 내부 드래그 MIME 직렬화와 호환한다.
        return [self.source_count, list(self.signature), [[p.index, p.rotation] for p in self.pages]]

    @classmethod
    def from_data(cls, data: list) -> PagePlan:
        count, signature, pages = data
        return cls(count, tuple(signature), tuple(PageEdit(*p) for p in pages))


def parse_page_range(text: str, count: int) -> tuple[int, ...]:
    """1-based 범위 입력을 순서대로 해석한다. 내림차순 범위도 지원한다."""
    if not text.strip():
        raise ValueError("포함할 페이지 범위를 입력하세요.")
    result = []
    seen = set()
    for token in text.split(","):
        match = re.fullmatch(r"\s*([0-9]+)\s*(?:-\s*([0-9]+)\s*)?", token)
        if not match:
            raise ValueError("페이지 범위 형식: 1-3, 5, 8-6")
        first = int(match[1])
        last = int(match[2]) if match[2] is not None else first
        if not (1 <= first <= count and 1 <= last <= count):
            raise ValueError(f"페이지 번호는 1~{count} 사이여야 합니다.")
        step = 1 if last >= first else -1
        for value in range(first, last + step, step):
            index = value - 1
            if index in seen:
                raise ValueError("같은 페이지를 중복 선택할 수 없습니다.")
            seen.add(index)
            result.append(index)
    return tuple(result)
