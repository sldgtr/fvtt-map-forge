"""Feature-specific native-window captures with assertions and Qt interactions."""
import json
import os
from pathlib import Path
from time import monotonic

os.environ.setdefault("LOCALAPPDATA", str(Path("test-output/local").resolve()))

from PySide6.QtCore import QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.project.project_io import load_project, save_project
from app.project.project_model import Project
from app.ui.gap_dialog import GapDialog
from app.ui.main_window import MainWindow
from app.ui.region_dialog import RegionDialog
from app.ui.theme import apply_theme
from app.walls.wall_model import Wall


def main():
    app = QApplication([])
    apply_theme(app)
    window = MainWindow()
    window.show()
    root = Path("test-output/v2-ui")
    root.mkdir(parents=True,exist_ok=True)
    checks = []

    def wait():
        deadline = monotonic()+30
        while window.jobs.pending:
            if monotonic()>deadline:
                raise TimeoutError("GUI operation timed out")
            QTest.qWait(20)
        QTest.qWait(50)

    def capture(name):
        QTest.qWait(50)
        window.workspace.fit_map()
        window.grab().save(str(root/f"{name}.png"))

    def install(name):
        window.files.install(Project(name,load_image(Path(f"resources/evaluation/{name}.png")),Grid(grid_size=50)))
        QTest.qWait(50)
        window.workspace.fit_map()

    install("clean_dungeon")
    QTest.mouseClick(window.analysis.panel.detect,Qt.MouseButton.LeftButton)
    wait()
    count = len(window.analysis.candidates)
    assert count >= 6 and not window.workspace.project.walls
    capture("review")
    checks.append("Native background wall/door review")
    for mode in ("map","walls","debug"):
        panel = window.analysis.panel
        panel.view_mode.setCurrentIndex(panel.view_mode.findData(mode))
        if mode=="map":
            assert not any(item.isVisible() for item in window.analysis.items.values())
        if mode=="walls":
            assert not window.workspace.map_item.isVisible()
        if mode=="debug":
            assert window.analysis.debug_item.isVisible()
        capture(mode)
    checks.append("Map-only, walls-only and debug comparison")
    panel.view_mode.setCurrentIndex(0)
    QTest.mouseClick(panel.accept_all,Qt.MouseButton.LeftButton)
    assert window.workspace.project.walls and not window.analysis.candidates
    capture("accepted")
    QTest.keyClick(window.workspace,Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier)
    assert len(window.analysis.candidates)==count and not window.workspace.project.walls
    path = root/"review-roundtrip.fvttmap"
    save_project(window.workspace.project,path)
    window.files.install(load_project(path),path)
    assert len(window.analysis.candidates)==count
    checks.append("Batch acceptance, Ctrl+Z and pending review roundtrip")

    install("cave")
    panel.preset.setCurrentIndex(panel.preset.findData("cave"))
    QTest.mouseClick(panel.detect,Qt.MouseButton.LeftButton)
    wait()
    assert window.analysis.state["diagnostics"]["closed_regions"]==1
    capture("cave")
    checks.append("Cave preset and simplified closed contour")

    region = RegionDialog(window.workspace.asset,window)
    region.show()
    QTest.qWait(80)
    a,b = (region.view.mapFromScene(QPointF(x,y)) for x,y in ((100,100),(500,450)))
    QTest.mousePress(region.view.viewport(),Qt.MouseButton.LeftButton,pos=a)
    QTest.mouseMove(region.view.viewport(),pos=b)
    QTest.mouseRelease(region.view.viewport(),Qt.MouseButton.LeftButton,pos=b)
    region.grab().save(str(root/"region.png"))
    assert region.box[2]-region.box[0] > 390
    region.close()
    checks.append("Original-pixel region mouse selection")

    install("clean_dungeon")
    walls = [Wall(100,200,300,200),Wall(304,200,650,200)]
    window.workspace.apply_walls({}, {w.id:w for w in walls})
    gap = GapDialog(window.analysis)
    gap.show()
    QTest.qWait(50)
    assert len(gap.gaps)==1
    gap.grab().save(str(root/"gap-dialog.png"))
    capture("gap-highlight")
    gap.fix(True)
    assert not gap.gaps
    gap.close()
    checks.append("Gap highlight and repair")
    window.analysis.panel.advanced_toggle.setChecked(True)
    capture("advanced")
    window.files.imported=False
    window.undo_stack.setClean()
    window.close()
    (root/"report.json").write_text(json.dumps({"passed":True,"checks":checks},indent=2),encoding="utf-8")
    print(json.dumps(checks))


if __name__ == "__main__":
    main()
