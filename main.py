"""PDF Helper GUI 진입점."""
import sys
from pathlib import Path

from pdf_helper.platform_setup import configure_qt_platform

# QApplication 및 QtGui 관련 import 전에 Qt 플랫폼을 결정한다.
QT_PLATFORM = configure_qt_platform()

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QIcon
from pdf_helper.window import PdfHelperWindow
from pdf_helper.diagnostics import enable_diagnostics, install_qt_logging, event, log_exception


def preview_smoke_test() -> int:
    """패키지 내부 PDFium 네이티브 라이브러리의 실제 렌더링을 검사한다."""
    import tempfile
    from pypdf import PdfWriter
    from pdf_helper.preview import render_pdf_page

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
    return 0


def main() -> int:
    if "--preview-smoke-test" in sys.argv:
        return preview_smoke_test()
    enable_diagnostics()
    event("QT_PLATFORM_SELECTED", platform=QT_PLATFORM)
    install_qt_logging()
    event("APP_INITIALIZING")
    try:
        app = QApplication(sys.argv)
        app.setApplicationName("PDF Helper")
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        icon_file = base / "assets" / "app-icon.png"
        if icon_file.is_file():
            app.setWindowIcon(QIcon(str(icon_file)))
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
