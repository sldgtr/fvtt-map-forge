"""Frozen-binary checks that exercise the same V2 pipeline and V1 exporter."""
from dataclasses import replace
from threading import Event

from app.analysis.models import AnalysisSettings, Cancelled
from app.analysis.pipeline import analyze
from app.foundry.exporter import export_scene
from app.foundry.scene_model import SceneModel
from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.project.project_io import load_project, save_project
from app.project.project_model import Project
from app.utils.paths import resource_path
from app.walls.door_editor import insert_door


def run_v2_checks(root, checks):
    asset = load_image(resource_path("resources/evaluation/clean_dungeon.png"))
    grid = Grid(grid_size=50)
    result = analyze(asset,AnalysisSettings(),grid)
    assert len(result.candidates) >= 6
    assert any(c.wall.type == "door" for c in result.candidates)
    checks.append("V2 offline centerlines, topology and experimental door candidates")
    project = Project("V2 self-test",asset,grid,metadata={"analysis":result.to_dict()})
    save_project(project,root/"v2-review.fvttmap")
    assert load_project(root/"v2-review.fvttmap") == project
    assert not project.walls
    checks.append("V2 candidate-only project roundtrip, excluded from accepted walls")
    project.walls = {c.wall.id:c.wall for c in result.candidates if c.wall.type == "wall"}
    for candidate in result.candidates:
        if candidate.wall.type == "door":
            before,after = insert_door(project.walls,candidate.wall)
            for key in before:
                project.walls.pop(key,None)
            project.walls.update(after)
    project.validate()
    for version in (13,14):
        export_scene(SceneModel.from_project(project),root/f"v2-export-{version}","uploads/v2-self-test",version)
    checks.append("V2 accepted walls and doors through unchanged Foundry 13/14 exporters")
    region = (80,80,720,520)
    partial = analyze(asset,replace(AnalysisSettings(),max_dimension=256),grid,region)
    assert partial.candidates
    assert all(region[0]<=x<=region[2] and region[1]<=y<=region[3] for c in partial.candidates for x,y in (c.wall.a,c.wall.b))
    cave = analyze(load_image(resource_path("resources/evaluation/cave.png")),AnalysisSettings.for_preset("cave"),grid)
    assert cave.diagnostics["closed_regions"] == 1 and cave.diagnostics["open_boundaries"] == 0
    checks.append("V2 scaled region coordinates and simplified closed cave")
    cancel = Event()
    cancel.set()
    try:
        analyze(asset,AnalysisSettings(),cancel=cancel)
    except Cancelled:
        pass
    else:
        raise AssertionError("Cancelled analysis did not stop")
    checks.append("V2 cooperative cancellation")
