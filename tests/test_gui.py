from pathlib import Path

from PySide6.QtCore import QPointF, Qt

from app.image.image_loader import load_image
from app.project.project_model import Project
from app.ui.main_window import MainWindow


def test_window_launch(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    assert window.windowTitle().startswith("FVTT Map Forge")
    assert window.isVisible()


def test_draw_move_and_zoom_coordinates(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    view = window.workspace
    view.set_project(Project("Demo", load_image(Path("resources/demo-map.png"))))
    view.editor.snap_grid = False
    view.editor.snap_endpoints = False
    qtbot.wait(30)
    def pixel(x, y):
        return view.mapFromScene(QPointF(x, y))
    view.set_mode("wall")
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel(200, 200))
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel(600, 200))
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel(600, 600))
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.RightButton, pos=pixel(600, 600))
    assert len(view.project.walls) == 2
    original = [w.coordinates for w in view.project.walls.values()]
    view.zoom(2)
    window.resize(1200, 780)
    assert [w.coordinates for w in view.project.walls.values()] == original
    view.fit_map()
    view.set_mode("select")
    qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel(400, 200))
    assert len(view.wall_layer.selected) == 1
    wall_id = next(iter(view.wall_layer.selected))
    view.editor.convert_selected("door")
    assert view.project.walls[wall_id].type == "door"
    qtbot.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel(200, 200))
    qtbot.mouseMove(view.viewport(), pos=pixel(240, 280))
    qtbot.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=pixel(240, 280))
    assert abs(view.project.walls[wall_id].x1 - 240) < 3
    assert abs(view.project.walls[wall_id].y1 - 280) < 3
    Path("test-output").mkdir(exist_ok=True)
    window.grab().save("test-output/wall-editor.png")
