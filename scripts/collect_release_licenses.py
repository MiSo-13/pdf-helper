"""배포 후보의 설치 의존성 고지 파일과 버전을 수집한다.

wheel의 파일 목록만으로 네이티브 구성요소의 전체 라이선스 및
Corresponding Source 제공 의무를 판정할 수 없다. 별도의 검토가 필요하다.
"""
from __future__ import annotations

from importlib.metadata import distribution, PackageNotFoundError
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile
import json
import os
import platform
import sys

PACKAGES = ("PyQt6", "PyQt6-Qt6", "PyQt6-sip", "pypdf", "pypdfium2",
            "Pillow", "cryptography", "cffi", "pycparser", "PyInstaller")
ROOT = Path(__file__).resolve().parent.parent


def is_notice(parts) -> bool:
    return any("license" in part.lower() or "copying" in part.lower()
               or part.lower().startswith(("notice", "copyright"))
               for part in parts)


def collect_licenses(output: Path) -> None:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"python": sys.version, "platform": platform.platform(), "packages": [],
                "missing_notices": [], "review_required": True}
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for package in PACKAGES:
            try:
                dist = distribution(package)
            except PackageNotFoundError:
                if package == "pycparser":  # 환경에 따라 선택적 의존성
                    continue
                raise
            files = []
            for entry in dist.files or ():
                if not is_notice(entry.parts) or ".." in entry.parts or entry.is_absolute():
                    continue
                path = Path(dist.locate_file(entry))
                if path.is_file():
                    name = f"packages/{package}/{entry.as_posix()}"
                    archive.write(path, name)
                    files.append(name)
            if package in ("pypdfium2", "Pillow") and not files:
                raise RuntimeError(f"{package} 배포 라이선스를 찾지 못했습니다.")
            if package == "pypdfium2" and not any("build_licenses" in name.lower() for name in files):
                raise RuntimeError("PDFium 네이티브 라이선스를 찾지 못했습니다.")
            if not files:
                manifest["missing_notices"].append(package)
            manifest["packages"].append({
                "name": package, "version": dist.version,
                "license": dist.metadata.get("License-Expression") or dist.metadata.get("License"),
                "project_urls": dist.metadata.get_all("Project-URL") or [],
                "notice_files": files,
            })
        python_notice = next((path for path in (
            Path(sys.base_prefix) / "LICENSE.txt",
            Path(sys.base_prefix) / "LICENSE",
            Path(sys.base_prefix) / "lib" / f"python{sys.version_info.major}.{sys.version_info.minor}" / "LICENSE.txt",
        ) if path.is_file()), None)
        if python_notice:
            archive.write(python_notice, "native/Python-LICENSE.txt")
        else:
            manifest["missing_notices"].append("Python runtime")
        openssl_dir = os.environ.get("PDF_HELPER_OPENSSL_DIR")
        if openssl_dir:
            prefix = Path(openssl_dir)
            matches = sorted(path for path in prefix.iterdir()
                             if path.is_file() and is_notice((path.name,)))
            for path in matches:
                archive.write(path, f"native/OpenSSL/{path.name}")
            if not matches:
                manifest["missing_notices"].append("statically linked OpenSSL")
        else:
            # wheel 내부 네이티브 OpenSSL 고지는 cryptography 항목과 별도로 검토한다.
            manifest["openssl_review"] = "Verify bundled OpenSSL and its notices."
        license_file = ROOT / "LICENSE"
        if license_file.is_file():
            archive.write(license_file, "project/LICENSE")
        archive.write(ROOT / "docs" / "licensing.md", "REVIEW.md")
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    print("License review archive created.")
    if manifest["missing_notices"]:
        print("Notices requiring review:", ", ".join(manifest["missing_notices"]))


if __name__ == "__main__":
    collect_licenses(Path(sys.argv[1]))
