"""공통 PDF Helper 아이콘을 생성하여 PyInstaller 패키지를 빌드한다."""
from __future__ import annotations

from pathlib import Path
import subprocess
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.generate_app_icon import generate

ROOT = Path(__file__).resolve().parent.parent


def build_command(platform: str | None = None) -> list[str]:
    platform = platform or sys.platform
    icon_dir = ROOT / "assets"
    png = icon_dir / "app-icon.png"
    if not png.is_file():
        raise FileNotFoundError("assets/app-icon.png이 없습니다. 먼저 python scripts/generate_app_icon.py를 실행하세요.")

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
           "--collect-all", "pypdfium2", "--collect-all", "pypdfium2_raw",
           "--collect-all", "pypdfium2_cfg", "--copy-metadata", "pypdfium2",
           "--hidden-import", "PIL.PngImagePlugin", "--hidden-import", "PIL.JpegImagePlugin",
           "--hidden-import", "PIL.PdfImagePlugin", "--copy-metadata", "Pillow",
           "--name", "PDF-Helper", "--add-data", f"{png}:assets"]
    if platform in ("win32", "darwin"):
        cmd.append("--windowed")
    if platform != "darwin":
        cmd.append("--onefile")
    icon = icon_dir / ("app-icon.ico" if platform == "win32" else "app-icon.icns" if platform == "darwin" else "app-icon.png")
    if not icon.is_file():
        raise FileNotFoundError(f"아이콘이 없습니다: {icon}")
    if platform in ("win32", "darwin"):
        cmd.extend(["--icon", str(icon)])
    cmd.append("main.py")
    return cmd


if __name__ == "__main__":
    generate(ROOT / "assets")
    subprocess.run(build_command(), check=True, cwd=ROOT)
