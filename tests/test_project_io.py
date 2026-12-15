import json
import zipfile
from pathlib import Path

import pytest

from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.project.project_io import load_project, save_project
from app.project.project_model import Project
from app.walls.wall_model import Wall


def test_portable_project_roundtrip(tmp_path):
    source = tmp_path / "原图.png"
    source.write_bytes(Path("resources/demo-map.png").read_bytes())
    wall = Wall(10.25, 20, 300, 500, "secret", properties={"future": 2})
    project = Project("地下城", load_image(source), Grid(grid_size=80, offset_x=23, offset_y=37), {wall.id: wall})
    path = tmp_path / "地图.fvttmap"
    save_project(project, path)
    source.unlink()
    loaded = load_project(path)
    assert loaded == project
    assert loaded.image.data == project.image.data
    with zipfile.ZipFile(path) as archive:
        manifest = archive.read("project.json").decode("utf-8")
        assert str(tmp_path) not in manifest


@pytest.mark.parametrize("change", ["version", "dimensions", "duplicate", "traversal"])
def test_invalid_container_rejected(tmp_path, change):
    wall = Wall(1, 2, 40, 50)
    project = Project("Demo", load_image(Path("resources/demo-map.png")), walls={wall.id: wall})
    good = tmp_path / "good.fvttmap"
    save_project(project, good)
    with zipfile.ZipFile(good) as archive:
        manifest = json.loads(archive.read("project.json"))
    if change == "version":
        manifest["projectVersion"] = 999
    elif change == "dimensions":
        manifest["map"]["width"] = 1
    elif change == "duplicate":
        manifest["walls"] *= 2
    else:
        manifest["map"]["asset"] = "../../outside.png"
    invalid = tmp_path / "invalid.fvttmap"
    with zipfile.ZipFile(invalid, "w") as archive:
        archive.writestr("project.json", json.dumps(manifest))
        archive.writestr("assets/map.png", project.image.data)
    with pytest.raises(ValueError):
        load_project(invalid)


def test_edits_during_save_do_not_discard_new_work(qtbot, tmp_path, monkeypatch):
    from app.ui.main_window import MainWindow
    window = MainWindow()
    qtbot.addWidget(window)
    project = Project("Live", load_image(Path("resources/demo-map.png")))
    window.files.install(project, tmp_path / "live.fvttmap")
    deferred = []
    switched = []
    monkeypatch.setattr(window.jobs, "start", lambda operation, callback: deferred.append((operation, callback)))
    window.files.save(on_success=lambda: switched.append(True))
    wall = Wall(1, 2, 40, 50)
    window.workspace.walls_requested.emit({}, {wall.id: wall}, "new edit")
    operation, callback = deferred.pop()
    callback(operation())
    qtbot.wait(10)
    assert not switched
    assert wall.id in project.walls
    assert not window.undo_stack.isClean()
    assert not load_project(tmp_path / "live.fvttmap").walls
