"""설치된 PDFium/Pillow wheel의 실제 배포 라이선스 파일을 ZIP으로 보관한다."""
from __future__ import annotations

from importlib.metadata import distribution
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import sys


def collect_licenses(output: Path) -> None:
    entries = []
    for package in ("pypdfium2", "Pillow"):
        dist = distribution(package)
        package_entries = []
        for entry in dist.files or ():
            if any("license" in part.lower() or "copying" in part.lower() for part in entry.parts):
                path = Path(dist.locate_file(entry))
                if path.is_file() and ".." not in entry.parts:
                    package_entries.append((entry, path))
        if not package_entries:
            raise RuntimeError(f"{package} 배포 라이선스를 찾지 못했습니다.")
        if package == "pypdfium2" and not any("build_licenses" in str(entry).lower() for entry, _ in package_entries):
            raise RuntimeError("PDFium 배포 라이선스를 찾지 못했습니다. 설치 wheel을 확인하세요.")
        entries.extend(package_entries)
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for entry, path in entries:
            archive.write(path, str(entry).replace("\\", "/"))


if __name__ == "__main__":
    collect_licenses(Path(sys.argv[1]))
