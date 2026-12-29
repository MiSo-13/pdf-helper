"""앱 전용 아이콘을 PNG/ICO/ICNS로 생성한다. 네트워크 접근 없음."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"

if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))

from pdf_helper.app_icon import create_icon


def generate(output: Path | None = None) -> None:
    output = OUT if output is None else Path(output)
    output.mkdir(parents=True, exist_ok=True)
    with create_icon() as canvas:
        canvas.save(output / "app-icon.png")
        canvas.save(output / "app-icon.ico", format="ICO",
                    sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
        canvas.save(output / "app-icon.icns", format="ICNS")
    print("PDF Helper icons generated.")


if __name__ == "__main__":
    generate()
