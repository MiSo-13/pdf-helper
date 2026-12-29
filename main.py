"""PDF Helper GUI 진입점."""
import sys
from pathlib import Path

from pdf_helper import __version__
from pdf_helper.platform_setup import configure_qt_platform

# QApplication 및 QtGui 관련 import 전에 Qt 플랫폼을 결정한다.
QT_PLATFORM = configure_qt_platform()

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon, QPixmap
from pdf_helper.app_icon import icon_png_bytes
from pdf_helper.window import PdfHelperWindow
from pdf_helper.diagnostics import enable_diagnostics, install_qt_logging, event, log_exception


def preview_smoke_test() -> int:
    """패키지의 AES, PDFium, 이미지 및 PDF 부가 기능을 검사한다."""
    import tempfile
    # pypdf는 암호화 모듈 ImportError를 fallback으로 숨길 수 있으므로
    # 패키지에서 네이티브 cryptography 로딩과 AES 연산부터 직접 확인한다.
    from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
    from pypdf import PdfWriter, PdfReader
    from PIL import Image
    from pdf_helper.preview import render_pdf_page, render_image_page
    from pdf_helper.service import merge_documents
    from pdf_helper.pdf_utilities import PdfOptions, split_destination

    # AES-256 CBC 단일 블록의 고정 테스트 벡터. 실제 사용자 비밀번호와 무관하다.
    encryptor = Cipher(algorithms.AES(bytes(32)), modes.CBC(bytes(16))).encryptor()
    ciphertext = encryptor.update(bytes(16)) + encryptor.finalize()
    if ciphertext != bytes.fromhex("dc95c078a2408989ad48a21492842087"):
        raise RuntimeError("cryptography AES-256 패키지 실행 검사 실패")

    with tempfile.TemporaryDirectory(prefix="pdf-helper-smoke-") as directory:
        path = Path(directory) / "smoke.pdf"
        writer = PdfWriter()
        try:
            writer.add_blank_page(width=100, height=200)
            with path.open("wb") as stream:
                writer.write(stream)
        finally:
            writer.close()
        page = render_pdf_page(path)
        if page.page_count != 1 or not page.pixels or page.width >= page.height:
            raise RuntimeError("PDFium 패키지 미리보기 검사 실패")
        images = [Path(directory) / name for name in ("smoke.png", "smoke.jpg")]
        for image_path in images:
            with Image.new("RGB", (60, 100), "red") as image:
                image.save(image_path)
            if render_image_page(image_path).image_size != (60, 100):
                raise RuntimeError("이미지 패키지 미리보기 검사 실패")
        merged = Path(directory) / "images.pdf"
        if merge_documents(images, merged) != 2 or len(PdfReader(merged).pages) != 2:
            raise RuntimeError("이미지 패키지 PDF 변환 검사 실패")
        if not render_pdf_page(merged).pixels:
            raise RuntimeError("이미지 변환 결과 PDFium 렌더링 검사 실패")
        result = Path(directory) / "encrypted.pdf"
        options = PdfOptions(compress=True, bookmarks=True, page_numbers=True, split_every=1)
        if merge_documents([path, merged], result, "smoke-password", options=options) != 3:
            raise RuntimeError("PDF 부가 기능 검사 실패")
        parts = sorted(split_destination(result).glob("*.pdf"))
        if len(parts) != 3:
            raise RuntimeError("분할 저장 검사 실패")
        for index, part in enumerate(parts, 1):
            reader = PdfReader(part)
            try:
                if not reader.is_encrypted or not reader.decrypt("smoke-password"):
                    raise RuntimeError("분할 결과 암호화 검사 실패")
                if f"{index} / 3" not in reader.pages[0].extract_text():
                    raise RuntimeError("분할 결과 페이지 번호 검사 실패")
            finally:
                reader.close()
    return 0


def application_icon() -> QIcon:
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)
        return QIcon(str(base / "assets" / "app-icon.png"))
    pixmap = QPixmap()
    pixmap.loadFromData(icon_png_bytes(), "PNG")
    return QIcon(pixmap)


def gui_smoke_test() -> int:
    """패키지의 Qt 플랫폼 플러그인과 메인 창 생성/종료를 검사한다."""
    app = QApplication([])
    icon = application_icon()
    if icon.isNull() or icon.pixmap(32, 32).isNull():
        raise RuntimeError("앱 아이콘 로딩 검사 실패")
    app.setWindowIcon(icon)
    # 설치 안내는 사용자 입력을 기다리는 모달이므로 패키지 검사는 실행하지 않는다.
    window = PdfHelperWindow(check_dependencies_on_startup=False)
    try:
        window.show()
        app.processEvents()
        if not window.isVisible() or window.files.count() != 0:
            raise RuntimeError("GUI 초기화 검사 실패")
    finally:
        window.close()
        app.processEvents()
    if window.isVisible():
        raise RuntimeError("GUI 종료 검사 실패")
    return 0


def main() -> int:
    if "--version" in sys.argv:
        print(__version__)
        return 0
    if "--preview-smoke-test" in sys.argv:
        return preview_smoke_test()
    if "--gui-smoke-test" in sys.argv:
        return gui_smoke_test()
    enable_diagnostics()
    event("QT_PLATFORM_SELECTED", platform=QT_PLATFORM)
    install_qt_logging()
    event("APP_INITIALIZING", version=__version__)
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("PDF Helper")
        app.setApplicationVersion(__version__)
        if sys.platform == "linux":
            app.setDesktopFileName("pdf-helper")
        app.setWindowIcon(application_icon())
        app.aboutToQuit.connect(lambda: event("APP_ABOUT_TO_QUIT"))
        window = PdfHelperWindow()
        window.show()
        event("MAIN_WINDOW_SHOWN")
        code = app.exec()
        event("APP_EXIT", code=code)
        return code
    except BaseException:
        log_exception("main")
        raise


if __name__ == "__main__":
    sys.exit(main())
