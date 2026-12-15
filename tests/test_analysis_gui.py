from pathlib import Path

from PySide6.QtCore import QPointF, Qt

from app.analysis.models import Candidate, MapAnalysisResult
from app.image.image_loader import load_image
from app.project.project_io import load_project, save_project
from app.project.project_model import Project
from app.ui.analysis_controller import AnalysisCommand
from app.ui.main_window import MainWindow
from app.walls.wall_model import Wall


def setup_window(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)
    window.show()
    window.files.install(Project("Review test", load_image(Path("resources/demo-map.png"))))
    qtbot.wait(30)
    window.workspace.fit_map()
    return window


def test_background_review_accept_undo_and_save(qtbot, tmp_path):
    window = setup_window(qtbot)
    controller = window.analysis
    qtbot.mouseClick(controller.panel.detect, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: not window.jobs.pending, timeout=15000)
    count = len(controller.candidates)
    assert count >= 4
    assert not window.workspace.project.walls
    candidate = next(iter(controller.candidates.values()))
    center = QPointF((candidate.wall.x1+candidate.wall.x2)/2, (candidate.wall.y1+candidate.wall.y2)/2)
    qtbot.mouseClick(window.workspace.viewport(), Qt.MouseButton.LeftButton, pos=window.workspace.mapFromScene(center))
    assert controller.selected_ids()
    qtbot.mouseClick(controller.panel.accept_all, Qt.MouseButton.LeftButton)
    assert len(window.workspace.project.walls) == count
    assert not controller.candidates
    window.history(False)
    assert len(controller.candidates) == count
    assert not window.workspace.project.walls
    path = tmp_path / "review.fvttmap"
    save_project(window.workspace.project, path)
    reopened = load_project(path)
    window.files.install(reopened, path)
    assert len(controller.candidates) == count
    controller.accept("all")
    window.workspace.wall_layer.select(set(reopened.walls), reopened.walls)
    window.workspace.editor.convert_selected("door")
    assert all(w.type == "door" for w in reopened.walls.values())


def test_review_reject_and_crop_undo(qtbot):
    from app.image.image_utils import crop_geometry
    from app.ui.commands import CropCommand
    window = setup_window(qtbot)
    c = Candidate(Wall(200,200,400,200), 0.9)
    state = MapAnalysisResult([c], {}).to_dict()
    window.undo_stack.push(AnalysisCommand(window.workspace, None, state))
    window.analysis.reject(True)
    assert not window.analysis.candidates
    window.history(False)
    assert c.wall.id in window.analysis.candidates
    project = window.workspace.project
    window.undo_stack.push(CropCommand(window.workspace, crop_geometry(project, (50,50,1000,800))))
    assert "analysis" not in project.metadata
    window.history(False)
    assert c.wall.id in window.analysis.candidates


def test_cancellation_keeps_review_and_no_stale_apply(qtbot):
    window = setup_window(qtbot)
    window.analysis.run()
    window.analysis.cancel()
    qtbot.waitUntil(lambda: not window.jobs.pending, timeout=15000)
    assert not window.workspace.project.walls
    assert window.analysis.state is None


def test_region_selection_and_background_coordinates(qtbot):
    from app.ui.region_dialog import RegionDialog
    window = setup_window(qtbot)
    dialog = RegionDialog(window.workspace.asset, window)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.wait(30)
    view = dialog.view
    p = view.mapFromScene(QPointF(100,100))
    q = view.mapFromScene(QPointF(750,650))
    qtbot.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=p)
    qtbot.mouseMove(view.viewport(), pos=q)
    qtbot.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=q)
    box = dialog.box
    assert abs(box[0]-100) < 3 and abs(box[2]-750) < 3
    dialog.close()
    window.analysis.panel.advanced.controls["max_dimension"].setValue(256)
    window.analysis.run(box)
    qtbot.waitUntil(lambda: not window.jobs.pending, timeout=15000)
    assert window.analysis.candidates
    for c in window.analysis.candidates.values():
        for x, y in (c.wall.a, c.wall.b):
            assert box[0] <= x <= box[2] and box[1] <= y <= box[3]
    assert window.workspace.asset.width == 1280


def test_gap_dialog_fix_ignore_undo(qtbot):
    from app.ui.gap_dialog import GapDialog
    window = setup_window(qtbot)
    walls = [Wall(100,200,300,200), Wall(304,200,500,200)]
    window.workspace.apply_walls({}, {w.id:w for w in walls})
    dialog = GapDialog(window.analysis)
    qtbot.addWidget(dialog)
    dialog.show()
    assert len(dialog.gaps) == 1
    dialog.fix(True)
    assert not dialog.gaps
    window.history(False)
    dialog.refresh()
    assert len(dialog.gaps) == 1
    dialog.ignore()
    assert not dialog.gaps
    dialog.close()


def test_drag_insert_door_and_batch_accept_doors(qtbot):
    window = setup_window(qtbot)
    view = window.workspace
    wall = Wall(100,200,600,200)
    view.apply_walls({}, {wall.id:wall})
    view.set_mode("insert_door")
    p, q = (view.mapFromScene(QPointF(x,200)) for x in (250,350))
    qtbot.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=p)
    qtbot.mouseMove(view.viewport(), pos=q)
    qtbot.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=q)
    assert sorted(w.type for w in view.project.walls.values()) == ["door", "wall", "wall"]
    window.history(False)
    assert view.project.walls == {wall.id:wall}
    door = Candidate(Wall(250,200,350,200,"door"),0.76)
    state = MapAnalysisResult([door], {}).to_dict()
    window.undo_stack.push(AnalysisCommand(view, None, state))
    window.analysis.accept("all")
    assert len(view.project.walls) == 3
    assert all(w.type != "wall" or w.x2 <= 250 or w.x1 >= 350 for w in view.project.walls.values())


def test_preset_and_advanced_settings_persist_without_detection(qtbot, tmp_path):
    window = setup_window(qtbot)
    panel = window.analysis.panel
    panel.preset.setCurrentIndex(panel.preset.findData("scanned"))
    panel.advanced.controls["min_length"].setValue(75)
    path = tmp_path / "settings.fvttmap"
    save_project(window.workspace.project, path)
    window.files.install(load_project(path), path)
    actual = window.analysis.current_settings()
    assert actual.preset == "scanned" and actual.adaptive and actual.min_length == 75


def test_accept_wall_after_door_does_not_reblock(qtbot):
    window = setup_window(qtbot)
    door = Wall(250,200,350,200,"door")
    window.workspace.apply_walls({}, {door.id:door})
    candidate = Candidate(Wall(100,200,600,200),0.9)
    state = MapAnalysisResult([candidate],{}).to_dict()
    window.undo_stack.push(AnalysisCommand(window.workspace,None,state))
    window.analysis.accept("all")
    assert len(window.workspace.project.walls) == 3
    assert all(w.type != "wall" or max(w.x1,w.x2)<=250 or min(w.x1,w.x2)>=350 for w in window.workspace.project.walls.values())


def test_setting_change_cancels_obsolete_detection(qtbot):
    window = setup_window(qtbot)
    window.analysis.run()
    window.analysis.panel.advanced.controls["min_length"].setValue(130)
    qtbot.waitUntil(lambda:not window.jobs.pending,timeout=15000)
    assert window.analysis.current_settings().min_length == 130
    assert not window.analysis.candidates
