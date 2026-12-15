from dataclasses import replace
from pathlib import Path

from app.image.image_loader import load_image
from app.project.project_model import Project
from app.ui.main_window import MainWindow
from app.walls.wall_model import Wall


def test_command_roundtrips(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    view = window.workspace
    project = Project("Demo", load_image(Path("resources/demo-map.png")))
    view.set_project(project)
    wall = Wall(10, 20, 100, 20)
    view.walls_requested.emit({}, {wall.id: wall}, "add")
    view.wall_layer.select({wall.id}, project.walls)
    view.editor.convert_selected("secret")
    moved = replace(project.walls[wall.id], y2=150)
    view.walls_requested.emit({wall.id: project.walls[wall.id]}, {wall.id: moved}, "move")
    original_grid = project.grid
    new_grid = replace(original_grid, grid_size=80, offset_x=23, offset_y=37)
    window.change_grid(new_grid)
    assert project.grid == new_grid
    view.editor.delete_selected()
    assert not project.walls
    for _ in range(5):
        window.undo_stack.undo()
    assert not project.walls and project.grid == original_grid
    for _ in range(5):
        window.undo_stack.redo()
    assert not project.walls and project.grid == new_grid
    window.undo_stack.undo()
    assert project.walls[wall.id] == moved


def test_grid_drag_is_one_undo_step(qtbot):
    from PySide6.QtCore import QPointF, Qt
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    view = window.workspace
    view.set_project(Project("Demo", load_image(Path("resources/demo-map.png"))))
    view.set_mode("grid")
    qtbot.wait(30)
    before = view.grid
    start = view.mapFromScene(QPointF(300, 300))
    end = view.mapFromScene(QPointF(331, 347))
    qtbot.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(view.viewport(), pos=end)
    qtbot.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=end)
    assert window.undo_stack.count() == 1
    assert abs(view.grid.offset_x - 31) < 3
    window.undo_stack.undo()
    assert view.grid == before


def test_crop_undo_restores_image_grid_and_segments(qtbot):
    from app.image.image_utils import crop_geometry
    from app.ui.commands import CropCommand
    window = MainWindow()
    qtbot.addWidget(window)
    view = window.workspace
    original = load_image(Path("resources/demo-map.png"))
    wall = Wall(10, 100, 400, 100, "door")
    project = Project("Crop", original, walls={wall.id: wall})
    view.set_project(project)
    grid = project.grid
    cropped = crop_geometry(project, (50, 60, 350, 300))
    window.undo_stack.push(CropCommand(view, cropped))
    assert view.asset.width == 300
    assert project.walls[wall.id].coordinates == (0, 40, 300, 40)
    window.history(False)
    assert project.image is original
    assert project.grid == grid
    assert project.walls[wall.id] == wall
    assert "1280" in window.panel.map_info.text()
    window.history(True)
    assert view.asset.width == 300
