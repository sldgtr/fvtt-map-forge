"""Launch a real Qt feature window, capture it, and record the V1 regression gate."""
import argparse
import os
from pathlib import Path

os.environ.setdefault("LOCALAPPDATA", str(Path("test-output/local").resolve()))

from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QLabel

from app.analysis.models import AnalysisSettings
from app.analysis.preprocessing import preprocess
from app.image.image_loader import load_image
from app.project.project_model import Project
from app.selftest import run_selftest
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("milestone", type=int)
    args = parser.parse_args()
    target = Path(f"test-output/milestone-{args.milestone:02}")
    target.mkdir(parents=True, exist_ok=True)
    assert run_selftest(target / "v1-selftest.json") == 0
    app = QApplication([])
    apply_theme(app)
    window = MainWindow()
    asset = load_image(Path("resources/demo-map.png"))
    window.files.install(Project("V2 检测验证", asset))
    window.show()
    if args.milestone < 6:
        prepared = preprocess(asset, AnalysisSettings())
        pixels = prepared.mask
        if args.milestone >= 2:
            from app.analysis.pipeline import analyze
            result = analyze(asset, AnalysisSettings())
            from app.analysis.debug import export_debug
            export_debug(result, target / "debug")
            pixels = result.debug["cleaned_walls"]
        fmt = QImage.Format.Format_Grayscale8 if pixels.ndim == 2 else QImage.Format.Format_RGB888
        preview = QLabel(window, windowFlags=window.windowFlags())
        preview.setWindowTitle(f"Milestone {args.milestone} · 分析预览")
        preview.setPixmap(QPixmap.fromImage(QImage(pixels.data, pixels.shape[1], pixels.shape[0], pixels.strides[0], fmt).copy()).scaled(900, 650))
        preview.show()
    else:
        window.analysis.run()

    def finish():
        if window.jobs.pending:
            QTimer.singleShot(100, finish)
            return
        window.workspace.fit_map()
        window.grab().save(str(target / "gui.png"))
        if args.milestone < 6:
            preview.grab().save(str(target / "preview.png"))
        window.files.imported = False
        window.undo_stack.setClean()
        app.quit()
    QTimer.singleShot(1200, finish)
    app.exec()
    print(f"GUI and V1 integration gate: {target}")


if __name__ == "__main__":
    main()
