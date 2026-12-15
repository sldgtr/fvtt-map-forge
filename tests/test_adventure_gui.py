from document_fixture import make_adventure

from app.document.pipeline import analyze_adventure
from app.ui.main_window import MainWindow


def test_adventure_review_undo_search_and_source(qtbot, tmp_path):
    window = MainWindow()
    qtbot.addWidget(window)
    adventure = window.adventure
    bundle = analyze_adventure(make_adventure(tmp_path / "fixture.pdf"))
    adventure.install(bundle)
    adventure.show()
    assert adventure.assets.count() == 3
    adventure.review("accepted", True)
    assert all(r.status == "accepted" for r in adventure.bundle.graph.relationships)
    adventure.history.undo()
    assert all(r.status == "proposed" for r in adventure.bundle.graph.relationships)
    adventure.search.setText("Varro")
    assert adventure.assets.count() == 1
    adventure.search.clear()
    adventure.select_id(bundle.graph.assets[0].id)
    adventure.go_source()
    qtbot.waitUntil(lambda: not adventure.jobs.pending)
    assert not adventure.preview.pixmap().isNull()
    adventure.open_map()
    assert window.workspace.project.image.width == 800
    assert len(adventure.bundle.maps) == 1
    window.files.imported = False
    window.undo_stack.setClean()
    adventure.imported = adventure.map_dirty = False
    adventure.history.setClean()


def test_adventure_background_save_keeps_new_edits_dirty(qtbot, tmp_path, monkeypatch):
    from threading import Event

    from app.document.storage import load_adventure, save_adventure
    window = MainWindow()
    qtbot.addWidget(window)
    adventure = window.adventure
    adventure.install(analyze_adventure(make_adventure(tmp_path / "fixture.pdf")))
    adventure.path = tmp_path / "saved.fvttmap"
    started, resume = Event(), Event()
    def slow_save(bundle, path):
        started.set()
        assert resume.wait(10)
        save_adventure(bundle, path)
    monkeypatch.setattr("app.document.storage.save_adventure", slow_save)
    adventure.save()
    qtbot.waitUntil(started.is_set)
    adventure.bundle.graph.name = "Changed during save"
    resume.set()
    qtbot.waitUntil(lambda: not adventure.jobs.pending)
    assert adventure.dirty
    assert load_adventure(adventure.path).graph.name != adventure.bundle.graph.name
    adventure.imported = adventure.map_dirty = False
    adventure.history.setClean()


def test_multimap_edits_survive_switch_save_reopen(qtbot, tmp_path):
    from app.document.storage import load_adventure, save_adventure
    from app.ui.commands import WallCommand
    from app.walls.wall_model import Wall
    window = MainWindow()
    qtbot.addWidget(window)
    adventure = window.adventure
    adventure.install(analyze_adventure(make_adventure(tmp_path / "fixture.pdf")))
    first, second = adventure.bundle.graph.assets[:2]
    adventure.select_id(first.id)
    adventure.open_map()
    wall = Wall(50, 50, 200, 50)
    window.undo_stack.push(WallCommand(window.workspace, {}, {wall.id: wall}, "test wall"))
    adventure.select_id(second.id)
    adventure.open_map()
    adventure.select_id(first.id)
    adventure.open_map()
    assert window.workspace.project.walls[wall.id] == wall
    save_adventure(adventure.bundle, tmp_path / "multi.fvttmap")
    loaded = load_adventure(tmp_path / "multi.fvttmap")
    assert loaded.maps[first.id].walls[wall.id] == wall
    assert len(loaded.maps) == 2
    window.files.imported = False
    window.undo_stack.setClean()
    adventure.imported = adventure.map_dirty = False
    adventure.history.setClean()


def test_fresh_pdf_smoke_exits_without_save_prompt(tmp_path):
    import os
    import subprocess
    import sys
    path = make_adventure(tmp_path / "fresh.pdf")
    environment = dict(os.environ, LOCALAPPDATA=str(tmp_path / "local"))
    screenshot = tmp_path / "smoke.png"
    result = subprocess.run([sys.executable, "-m", "app.main", str(path), "--adventure", "--smoke-test",
                             "--screenshot", str(screenshot)], env=environment, timeout=20,
                            creationflags=subprocess.CREATE_NO_WINDOW)
    assert result.returncode == 0 and screenshot.is_file()
