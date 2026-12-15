"""Application entry point; smoke mode also works in the frozen executable."""
import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme
from app.utils.logging import configure_logging


def main() -> int:
    parser = argparse.ArgumentParser(description="FVTT Map Forge")
    parser.add_argument("path", nargs="?")
    parser.add_argument("--smoke-test", action="store_true")
    parser.add_argument("--screenshot", type=Path)
    parser.add_argument("--self-test", type=Path, metavar="REPORT_JSON")
    parser.add_argument("--detect-walls", action="store_true", help="Run offline analysis after opening the map")
    parser.add_argument("--adventure", action="store_true", help="Analyze the supplied PDF as an adventure")
    args = parser.parse_args()
    configure_logging()
    if args.self_test:
        from app.selftest import run_selftest
        return run_selftest(args.self_test)
    app = QApplication(sys.argv[:1])
    app.setApplicationName("FVTT Map Forge")
    app.setOrganizationName("MapForge")
    apply_theme(app)

    def exception_hook(kind: type, error: BaseException, traceback: object) -> None:
        logging.getLogger(__name__).error("Unhandled exception", exc_info=(kind, error, traceback))
        QMessageBox.critical(None, "操作失败", f"{error}\n详细信息已记录到应用日志。")

    sys.excepthook = exception_hook
    window = MainWindow()
    window.show()
    if args.path and hasattr(window, "open_path"):
        if args.adventure:
            window.show_adventure()
            QTimer.singleShot(0, lambda: window.adventure.analyze(Path(args.path)))
        else:
            QTimer.singleShot(0, lambda: window.open_path(Path(args.path)))
    if args.smoke_test or args.screenshot or args.detect_walls:
        detection_started = False
        def finish() -> None:
            nonlocal detection_started
            if window.jobs.pending or window.adventure.jobs.pending:
                QTimer.singleShot(100, finish)
                return
            if args.detect_walls and not detection_started and window.workspace.project:
                detection_started = True
                window.analysis.run()
                QTimer.singleShot(200, finish)
                return
            if args.screenshot:
                args.screenshot.parent.mkdir(parents=True, exist_ok=True)
                surface = window.adventure if window.adventure.isVisible() else window
                surface.grab().save(str(args.screenshot))
            logging.info("GUI smoke test completed")
            if args.smoke_test:
                window.files.imported = False
                window.undo_stack.setClean()
                window.adventure.imported = False
                window.adventure.map_dirty = False
                window.adventure.history.setClean()
                app.quit()
        QTimer.singleShot(1000, finish)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
