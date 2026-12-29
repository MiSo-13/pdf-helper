"""LibreOffice 변환 프로세스의 제한 시간 및 협력적 취소."""
from __future__ import annotations

import os
import signal
import subprocess
import time

from .merge_control import MergeControl


def _stop_process(process: subprocess.Popen) -> None:
    # POSIX에서는 우리가 생성한 전용 세션만 종료한다.
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    else:
        # Windows에서는 전용 LibreOffice 프로필의 실행 프로세스 트리만 종료한다.
        # 이미 끝난 부모의 PID를 대상으로 taskkill하지 않는다.
        if process.poll() is None:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True, timeout=5, check=False,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
            if process.poll() is None:
                process.kill()
    # 자식이 파이프를 계속 점유하더라도 무한 대기하지 않는다.
    try:
        process.communicate(timeout=5)
    except subprocess.TimeoutExpired:
        if process.stdout:
            process.stdout.close()
        if process.stderr:
            process.stderr.close()
        process.wait(timeout=5)


def run_cancellable(command: list[str], control: MergeControl,
                    timeout: float = 120) -> subprocess.CompletedProcess:
    control.checkpoint()
    options = {"start_new_session": True} if os.name == "posix" else {
        "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    }
    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, errors="replace", **options,
    )
    deadline = time.monotonic() + timeout
    try:
        while True:
            control.checkpoint()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(command, timeout)
            try:
                stdout, stderr = process.communicate(timeout=min(0.2, remaining))
            except subprocess.TimeoutExpired:
                continue
            control.checkpoint()
            return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
    except BaseException:
        _stop_process(process)
        raise
