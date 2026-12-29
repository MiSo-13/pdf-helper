"""설치형 Linux 앱의 사용자별 저장 경로."""
from __future__ import annotations

import os
from pathlib import Path
import sys


def is_deb_install() -> bool:
    """배포 패키지 경로에서 실행되는 동결 앱만 시스템 설치로 취급한다."""
    return (
        sys.platform == "linux"
        and getattr(sys, "frozen", False)
        and Path(sys.executable).resolve() == Path("/usr/bin/pdf-helper")
    )


def xdg_directory(variable: str, fallback: str) -> Path:
    value = os.environ.get(variable, "")
    path = Path(value)
    # XDG 변수는 절대 경로만 유효하다.
    root = path if path.is_absolute() else Path.home() / fallback
    return root / "pdf-helper"
