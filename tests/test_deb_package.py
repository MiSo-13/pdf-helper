"""Debian 설치 패키지와 사용자별 저장 경로 검증."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pdf_helper import __version__, diagnostics, settings
from pdf_helper.storage_paths import xdg_directory
from scripts.build_deb import build_deb


class StoragePathTests(unittest.TestCase):
    def test_system_install_uses_xdg_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(sys, "platform", "linux"),
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", "/usr/bin/pdf-helper"),
                patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "config"),
                                        "XDG_STATE_HOME": str(root / "state")}),
            ):
                expected = root / "config/pdf-helper/settings.json"
                self.assertEqual(settings.settings_path(), expected)
                self.assertEqual(diagnostics.log_directory(), root / "state/pdf-helper/logs")
                store = settings.SettingsStore()
                self.assertTrue(expected.is_file())
                self.assertTrue(store.update_output_path(root / "output.pdf"))
                self.assertEqual(settings.SettingsStore().last_output_directory, str(root))

    def test_default_and_relative_xdg_paths(self):
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": "relative"}, clear=False):
            self.assertEqual(xdg_directory("XDG_CONFIG_HOME", ".config"),
                             Path.home() / ".config/pdf-helper")
        with patch.dict(os.environ, {"XDG_STATE_HOME": ""}, clear=False):
            self.assertEqual(xdg_directory("XDG_STATE_HOME", ".local/state"),
                             Path.home() / ".local/state/pdf-helper")

    def test_portable_install_preserves_existing_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            with (
                patch.object(sys, "platform", "linux"),
                patch.object(sys, "frozen", True, create=True),
                patch.object(sys, "executable", str(root / "PDF-Helper")),
                patch.dict(os.environ, {"XDG_CONFIG_HOME": str(root / "config")}),
            ):
                self.assertEqual(settings.settings_path(), root / "data/config/settings.json")
                self.assertEqual(diagnostics.log_directory(), root / "logs")


@unittest.skipUnless(shutil.which("dpkg-deb"), "dpkg-deb is required")
class DebPackageTests(unittest.TestCase):
    def test_build_both_architectures(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            binary = root / "PDF-Helper"
            binary.write_bytes(b"#!/bin/sh\necho test\n")
            notices = root / "THIRD-PARTY-LICENSES.zip"
            with ZipFile(notices, "w") as archive:
                archive.writestr("manifest.json", "{}")

            for architecture, glibc in (("amd64", "2.35"), ("arm64", "2.39")):
                with self.subTest(architecture=architecture):
                    deb = build_deb(binary, notices, root, architecture=architecture)
                    self.assertEqual(deb.name, f"pdf-helper_{__version__}_{architecture}.deb")

                    def field(name):
                        return subprocess.check_output(
                            ["dpkg-deb", "-f", str(deb), name], text=True).strip()

                    self.assertEqual(field("Package"), "pdf-helper")
                    self.assertEqual(field("Version"), __version__)
                    self.assertEqual(field("Architecture"), architecture)
                    self.assertIn(f"libc6 (>= {glibc})", field("Depends"))
                    self.assertIn("libxcb-cursor0", field("Depends"))
                    self.assertEqual(field("Suggests"), "libreoffice-writer")
                    extracted = root / architecture
                    subprocess.run(["dpkg-deb", "-R", str(deb), str(extracted)], check=True)
                    executable = extracted / "usr/bin/pdf-helper"
                    self.assertEqual(executable.read_bytes(), binary.read_bytes())
                    self.assertEqual(executable.stat().st_mode & 0o777, 0o755)
                    desktop = extracted / "usr/share/applications/pdf-helper.desktop"
                    self.assertIn("Exec=/usr/bin/pdf-helper", desktop.read_text())
                    self.assertIn("Icon=pdf-helper", desktop.read_text())
                    if shutil.which("desktop-file-validate"):
                        subprocess.run(["desktop-file-validate", str(desktop)], check=True)
                    for size in (48, 128, 256):
                        self.assertTrue((extracted / f"usr/share/icons/hicolor/{size}x{size}/apps/pdf-helper.png").is_file())
                    doc = extracted / "usr/share/doc/pdf-helper"
                    self.assertEqual((doc / notices.name).read_bytes(), notices.read_bytes())
                    self.assertTrue((doc / "copyright").is_file())
                    self.assertTrue((doc / "licensing.md").is_file())
                    subprocess.run(["md5sum", "-c", "DEBIAN/md5sums"], cwd=extracted, check=True)
