"""릴리즈 고지 자료와 버전 관리 검증."""
from pathlib import Path, PurePosixPath
from zipfile import ZipFile
from importlib.metadata import PackageNotFoundError
from email.message import Message
import json

import pytest

from scripts import collect_release_licenses as collector
from pdf_helper import __version__


def test_version_matches_changelog():
    root = Path(__file__).resolve().parents[1]
    assert "## " + __version__ + " " in (root / "CHANGELOG.md").read_text(encoding="utf-8")


def test_collect_licenses_manifest_and_missing_notices(tmp_path, monkeypatch):
    root = tmp_path / "project"
    (root / "docs").mkdir(parents=True)
    (root / "docs" / "licensing.md").write_text("review", encoding="utf-8")
    (root / "LICENSE").write_text("test-only license", encoding="utf-8")
    monkeypatch.setattr(collector, "ROOT", root)
    wheel = tmp_path / "wheel"
    wheel.mkdir()
    for rel in ("pdfium/build_licenses/LICENSE", "pillow.dist-info/licenses/LICENSE", "qt.dist-info/COPYING"):
        path = wheel / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(rel, encoding="utf-8")
    entries = {
        "pypdfium2": ["pdfium/build_licenses/LICENSE", "../outside/LICENSE", "/outside/LICENSE"],
        "Pillow": ["pillow.dist-info/licenses/LICENSE"],
        "PyQt6": ["qt.dist-info/COPYING"],
    }

    class FakeDistribution:
        version = "1.2.3"

        def __init__(self, package):
            self.files = [PurePosixPath(path) for path in entries.get(package, [])]
            self.metadata = Message()
            self.metadata["License-Expression"] = "TEST"
            self.metadata["Project-URL"] = "Source, https://example.invalid/"

        def locate_file(self, entry):
            return wheel / entry

    def fake_distribution(package):
        if package == "pycparser":
            raise PackageNotFoundError(package)
        return FakeDistribution(package)

    monkeypatch.setattr(collector, "distribution", fake_distribution)
    openssl = tmp_path / "openssl"
    openssl.mkdir()
    (openssl / "LICENSE.txt").write_text("openssl notice", encoding="utf-8")
    monkeypatch.setenv("PDF_HELPER_OPENSSL_DIR", str(openssl))
    output = tmp_path / "dist" / "THIRD-PARTY-LICENSES.zip"
    collector.collect_licenses(output)
    with ZipFile(output) as archive:
        names = archive.namelist()
        manifest = json.loads(archive.read("manifest.json"))
        assert manifest["review_required"] is True
        assert "PyQt6-Qt6" in manifest["missing_notices"]
        assert any(p["name"] == "pypdfium2" and p["version"] == "1.2.3" for p in manifest["packages"])
        assert "project/LICENSE" in names
        assert "native/OpenSSL/LICENSE.txt" in names
        assert "REVIEW.md" in names
        assert "packages/pypdfium2/pdfium/build_licenses/LICENSE" in names
        assert not any("outside" in name for name in names)


def test_missing_pdfium_native_notice_is_not_silently_accepted(tmp_path, monkeypatch):
    monkeypatch.setattr(collector, "PACKAGES", ("pypdfium2",))
    file = tmp_path / "LICENSE"
    file.write_text("wrapper only", encoding="utf-8")

    class FakeDistribution:
        files = [PurePosixPath("LICENSE")]
        def locate_file(self, entry):
            return file

    monkeypatch.setattr(collector, "distribution", lambda package: FakeDistribution())
    with pytest.raises(RuntimeError, match="PDFium 네이티브"):
        collector.collect_licenses(tmp_path / "bad.zip")
