"""설치된 PDFium wheel의 실제 배포 라이선스 파일을 ZIP으로 보관한다."""
from __future__ import annotations

from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import sys


def collect_licenses(output: Path) -> None:
    dist = distribution("pypdfium2")
    entries = []
    for entry in dist.files or ():
        # wheel의 dist-info/licenses 아래 PDFium 및 서드파티 라이선스 포함.
        if any("license" in part.lower() for part in entry.parts):
            path = Path(dist.locate_file(entry))
            if path.is_file() and ".." not in entry.parts:
                entries.append((entry, path))
    if not entries or not any("build_licenses" in str(entry).lower() for entry, _ in entries):
        raise RuntimeError("PDFium 배포 라이선스를 찾지 못했습니다. 설치 wheel을 확인하세요.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for entry, path in entries:
            archive.write(path, str(entry).replace("\\", "/"))


if __name__ == "__main__":
    collect_licenses(Path(sys.argv[1]))
