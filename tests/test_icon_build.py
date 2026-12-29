"""외부 이미지 없는 아이콘 생성 및 플랫폼별 패키징 검사."""
from pathlib import Path

import pytest
from scripts import build_with_icon, generate_app_icon
from pdf_helper.app_icon import create_icon, icon_png_bytes
from PIL import Image
from io import BytesIO


def test_build_requires_icon(tmp_path, monkeypatch):
    monkeypatch.setattr(build_with_icon, "ROOT", tmp_path)
    with pytest.raises(FileNotFoundError):
        build_with_icon.build_command("linux")


@pytest.mark.parametrize("platform,suffix", [
    ("win32", ".ico"), ("darwin", ".icns"), ("linux", ".png")
])
def test_packaging_icon_by_platform(tmp_path, monkeypatch, platform, suffix):
    folder = tmp_path / "assets"
    folder.mkdir()
    (folder / "app-icon.png").write_bytes(b"fake")
    (folder / ("app-icon" + suffix)).write_bytes(b"fake")
    monkeypatch.setattr(build_with_icon, "ROOT", tmp_path)
    command = build_with_icon.build_command(platform)
    assert "--add-data" in command
    assert "pypdfium2_raw" in command
    assert "PIL.PngImagePlugin" in command
    assert "PIL.JpegImagePlugin" in command
    assert "PIL.PdfImagePlugin" in command
    assert "--copy-metadata" in command
    assert ("--icon" in command) == (platform != "linux")
    if platform != "linux":
        assert command[command.index("--icon") + 1].endswith(suffix)
    assert command[command.index("--add-data") + 1].endswith(":assets")
    assert ("--onefile" in command) == (platform != "darwin")


def test_generated_icons_have_shared_original_and_formats(tmp_path):
    generate_app_icon.generate(tmp_path)
    for name, fmt in (("app-icon.png", "PNG"), ("app-icon.ico", "ICO"), ("app-icon.icns", "ICNS")):
        with Image.open(tmp_path / name) as image:
            assert image.format == fmt
            rgba = image.convert("RGBA")
            assert rgba.getpixel((0, 0))[3] == 0
            assert rgba.getpixel((rgba.width // 2, rgba.height // 2))[3] == 255
    with Image.open(tmp_path / "app-icon.ico") as ico:
        assert (16, 16) in ico.ico.sizes()
        assert (256, 256) in ico.ico.sizes()


def test_source_icon_matches_generated_png_and_small_sizes(tmp_path):
    generate_app_icon.generate(tmp_path)
    with Image.open(tmp_path / "app-icon.png") as generated, Image.open(BytesIO(icon_png_bytes(1024))) as source:
        assert generated.tobytes() == source.tobytes()
    with create_icon(32) as small:
        assert small.size == (32, 32)
        assert small.getpixel((0, 0))[3] == 0
        assert small.getbbox() is not None


def test_build_does_not_silently_skip_missing_native_icon(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app-icon.png").write_bytes(b"fake")
    monkeypatch.setattr(build_with_icon, "ROOT", tmp_path)
    for platform in ("win32", "darwin"):
        with pytest.raises(FileNotFoundError):
            build_with_icon.build_command(platform)


def test_icon_generator_with_legacy_console_encoding(tmp_path, monkeypatch):
    import sys
    from io import BytesIO, TextIOWrapper

    output = BytesIO()
    with TextIOWrapper(output, encoding="cp1252") as console:
        with monkeypatch.context() as patch:
            patch.setattr(sys, "stdout", console)
            generate_app_icon.generate(tmp_path / "한글")
            console.flush()
        assert b"PDF Helper icons generated." in output.getvalue()
