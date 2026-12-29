"""분할 결과 디렉터리를 원자적으로 공개하며 기존 대상은 절대 교체하지 않는다."""
from __future__ import annotations

import ctypes
import errno
import os
from pathlib import Path
import sys


def publish_directory(source: Path, destination: Path) -> None:
    """동일 파일시스템의 디렉터리를 no-replace 방식으로 이동한다.

    지원되지 않는 파일시스템/플랫폼에서는 덮어쓸 수 있는 rename으로
    폴백하지 않는다. 호출자가 스테이징 폴더를 정리한다.
    """
    if os.name == "nt":
        os.rename(source, destination)  # Windows rename은 기존 대상을 거부한다.
        return
    libc = ctypes.CDLL(None, use_errno=True)
    src, dst = os.fsencode(source), os.fsencode(destination)
    if sys.platform.startswith("linux"):
        fn = getattr(libc, "renameat2", None)
        if fn is not None:
            fn.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int,
                           ctypes.c_char_p, ctypes.c_uint]
            fn.restype = ctypes.c_int
            result = fn(-100, src, -100, dst, 1)  # AT_FDCWD, RENAME_NOREPLACE
        else:
            raise OSError(errno.ENOSYS, "안전한 분할 폴더 이동을 지원하지 않는 Linux 환경입니다.")
    elif sys.platform == "darwin":
        fn = getattr(libc, "renamex_np", None)
        if fn is None:
            raise OSError(errno.ENOSYS, "안전한 분할 폴더 이동을 지원하지 않는 macOS 환경입니다.")
        fn.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
        fn.restype = ctypes.c_int
        result = fn(src, dst, 0x00000004)  # RENAME_EXCL
    else:
        raise OSError(errno.ENOSYS, "안전한 분할 폴더 이동을 지원하지 않는 운영체제입니다.")
    if result != 0:
        code = ctypes.get_errno()
        if code in (errno.EEXIST, errno.ENOTEMPTY):
            raise FileExistsError(code, "분할 결과 폴더가 이미 있습니다.", str(destination))
        if code in (errno.ENOSYS, errno.EINVAL, errno.EOPNOTSUPP):
            raise OSError(code, "이 파일시스템은 안전한 분할 폴더 이동을 지원하지 않습니다. 다른 저장 위치를 선택하세요.",
                          str(destination))
        raise OSError(code, os.strerror(code), str(destination))
