"""Linux PyInstaller 실행 파일을 설치 가능한 Debian 패키지로 만든다."""
from __future__ import annotations

import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pdf_helper import __version__
from pdf_helper.app_icon import icon_png_bytes

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = "pdf-helper"
MIN_GLIBC = {"amd64": "2.35", "arm64": "2.39"}
# Debian/Ubuntu runtime packages for Qt X11 and graphics; the bundled
# Qt libraries themselves are not installed from the system repository.
# https://doc.qt.io/qt-6/linux-requirements.html
QT_DEPENDENCIES = (
    "libegl1", "libgl1", "libx11-6", "libx11-xcb1", "libxext6",
    "libxrender1", "libxfixes3", "libxi6", "libxcb1", "libxcb-glx0",
    "libxcb-render0", "libxcb-render-util0", "libxcb-shape0", "libxcb-randr0",
    "libxcb-xfixes0", "libxcb-xkb1", "libxcb-sync1", "libxcb-shm0",
    "libxcb-icccm4", "libxcb-keysyms1", "libxcb-image0", "libxcb-util1",
    "libxcb-cursor0", "libxkbcommon0", "libxkbcommon-x11-0",
    "libfontconfig1", "libfreetype6", "libsm6", "libice6", "libdbus-1-3",
    "libglib2.0-0 | libglib2.0-0t64", "libstdc++6",
)
DESKTOP_ENTRY = """[Desktop Entry]
Type=Application
Name=PDF Helper
Comment=Merge and edit PDF documents
Comment[ko]=PDF 병합 및 편집
Exec=/usr/bin/pdf-helper
Icon=pdf-helper
Terminal=false
Categories=Office;
"""


def host_architecture() -> str:
    return subprocess.check_output(["dpkg", "--print-architecture"], text=True).strip()


def write_file(root: Path, relative: str, content: str | bytes) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    path.chmod(0o644)
    return path


def build_deb(
    binary: Path, notices: Path, output_dir: Path, *, architecture: str | None = None,
) -> Path:
    architecture = architecture or host_architecture()
    if architecture not in MIN_GLIBC:
        raise ValueError(f"지원하지 않는 Debian 아키텍처: {architecture}")
    for path in (binary, notices, ROOT / "LICENSE", ROOT / "docs" / "licensing.md"):
        if not path.is_file() or path.stat().st_size == 0:
            raise FileNotFoundError(f"패키지 필수 파일이 없습니다: {path}")

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{PACKAGE}_{__version__}_{architecture}.deb"
    with tempfile.TemporaryDirectory(prefix="pdf-helper-deb-") as temporary:
        root = Path(temporary) / "package"
        root.mkdir(mode=0o755)
        executable = root / "usr/bin/pdf-helper"
        executable.parent.mkdir(parents=True)
        shutil.copyfile(binary, executable)
        executable.chmod(0o755)

        write_file(root, "usr/share/applications/pdf-helper.desktop", DESKTOP_ENTRY)
        for size in (48, 128, 256):
            write_file(root, f"usr/share/icons/hicolor/{size}x{size}/apps/pdf-helper.png",
                       icon_png_bytes(size))
        doc = "usr/share/doc/pdf-helper"
        write_file(root, f"{doc}/copyright",
                   "PDF Helper\nSource: https://github.com/MiSo-13/pdf-helper\n"
                   "License: GPL-3.0-only\n\n" + (ROOT / "LICENSE").read_text(encoding="utf-8"))
        write_file(root, f"{doc}/licensing.md", (ROOT / "docs/licensing.md").read_bytes())
        notice_file = root / doc / "THIRD-PARTY-LICENSES.zip"
        shutil.copyfile(notices, notice_file)
        notice_file.chmod(0o644)

        # 패키지 설치 파일의 무결성 검증에 사용한다.
        payload = sorted(path for path in root.rglob("*") if path.is_file())
        installed_size = sum((path.stat().st_size + 1023) // 1024 for path in payload)
        checksums = []
        for path in payload:
            with path.open("rb") as stream:
                digest = hashlib.file_digest(stream, "md5").hexdigest()
            checksums.append(f"{digest}  {path.relative_to(root).as_posix()}")
        write_file(root, "DEBIAN/md5sums", "\n".join(checksums) + "\n")

        dependencies = ", ".join((f"libc6 (>= {MIN_GLIBC[architecture]})", *QT_DEPENDENCIES))
        write_file(root, "DEBIAN/control", f"""Package: {PACKAGE}
Version: {__version__}
Section: utils
Priority: optional
Architecture: {architecture}
Maintainer: PDF Helper maintainers <72727535+MiSo-13@users.noreply.github.com>
Installed-Size: {installed_size}
Depends: {dependencies}
Suggests: libreoffice-writer
Homepage: https://github.com/MiSo-13/pdf-helper
Description: Offline PDF merger and editor
 Merge, split and edit PDFs, and combine images and Word documents.
""")
        subprocess.run(
            ["dpkg-deb", "--root-owner-group", "-Zxz", "--build", str(root), str(output)],
            check=True,
        )
    return output


if __name__ == "__main__":
    print(build_deb(ROOT / "dist/PDF-Helper", ROOT / "dist/THIRD-PARTY-LICENSES.zip",
                    ROOT / "dist"))
