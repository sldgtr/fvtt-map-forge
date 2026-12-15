import json
from pathlib import Path

import pytest
from PIL import Image, ImageChops

from app.foundry.alignment import alignment_for
from app.foundry.exporter import export_scene
from app.foundry.scene_model import SceneModel
from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.project.project_model import Project
from app.walls.wall_model import Wall


def make_scene(grid=None):
    walls = [Wall(100.25, 200, 500, 200, kind) for kind in ("wall", "door", "secret")]
    return SceneModel.from_project(Project("地下城", load_image(Path("resources/demo-map.png")),
                                           grid or Grid(grid_size=80, offset_x=23, offset_y=37), {w.id: w for w in walls}))


@pytest.mark.parametrize("version", [13, 14])
def test_native_schema_coordinates_and_lossless_image(tmp_path, version):
    scene = make_scene()
    plan = alignment_for(scene)
    assert (plan.left, plan.top) == (57, 43)
    target = export_scene(scene, tmp_path / "export", "uploads/map-forge/test", version, optimized=False)
    data = json.loads((target / "scene.json").read_text(encoding="utf-8"))
    assert data["padding"] == 0
    assert data["grid"]["size"] == 80
    assert [w["door"] for w in data["walls"]] == [0, 1, 2]
    assert all(w["ds"] == 0 and w["move"] == 20 and w["sight"] == 20 for w in data["walls"])
    assert data["walls"][0]["c"] == [157, 243, 557, 243]
    assert all(type(n) is int for wall in data["walls"] for n in wall["c"])
    transform = json.loads((target / "transform.json").read_text(encoding="utf-8"))
    assert transform["wallCoordinateMaxErrorPx"] == 0.25
    if version == 14:
        assert "background" not in data
        assert data["initialLevel"] == data["levels"][0]["_id"]
        assert data["walls"][0]["levels"] == [data["initialLevel"]]
        ref = data["levels"][0]["background"]["src"]
    else:
        assert "levels" not in data
        ref = data["background"]["src"]
    assert ref == "uploads/map-forge/test/map.png"
    with Image.open(target / "assets/map.png") as exported, scene.image.open() as original:
        assert exported.size == (data["width"], data["height"])
        region = exported.crop((plan.left, plan.top, plan.left + original.width, plan.top + original.height))
        assert ImageChops.difference(region.convert("RGB"), original.convert("RGB")).getbbox() is None
    assert (target / "assets/original.png").read_bytes() == scene.image.data
    assert scene.walls[0].a == (100.25, 200)


def test_small_grid_uses_same_scale_for_image_grid_and_walls(tmp_path):
    scene = make_scene(Grid(grid_size=10, offset_x=-7, offset_y=3))
    plan = alignment_for(scene)
    assert plan.scale == 2 and plan.grid_size == 20
    assert plan.inverse(plan.point((23.4, 77.5))) == pytest.approx((23.4, 77.5))
    point_on_grid = scene.grid.snap((130, 160))
    x, y = plan.point(point_on_grid)
    assert x % plan.grid_size == 0 and y % plan.grid_size == 0
    target = export_scene(scene, tmp_path / "scaled", "uploads/scaled", optimized=True)
    with Image.open(target / "assets/map.webp") as image:
        assert image.size == (plan.width, plan.height)
    data = json.loads((target / "scene.json").read_text(encoding="utf-8"))
    assert data["walls"][0]["c"][:2] == [round(v) for v in plan.point(scene.walls[0].a)]


def test_original_export_preserves_bytes_when_aligned(tmp_path):
    scene = make_scene(Grid(grid_size=80))
    assert alignment_for(scene).unchanged
    target = export_scene(scene, tmp_path / "original", "uploads/demo", optimized=False)
    assert (target / "assets/map.png").read_bytes() == scene.image.data


def test_current_foundry_minimum_grid_requires_no_resizing():
    scene = make_scene(Grid(grid_size=20))
    plan = alignment_for(scene)
    assert plan.scale == 1 and plan.grid_size == 20


def test_export_failure_does_not_clobber_existing(tmp_path):
    target = tmp_path / "existing"
    target.mkdir()
    marker = target / "keep.txt"
    marker.write_text("keep")
    with pytest.raises(FileExistsError):
        export_scene(make_scene(), target, "uploads/demo")
    assert marker.read_text() == "keep"


@pytest.mark.parametrize("folder", ["C:/maps", "../maps", "/maps", "uploads//map", "uploads/../map", "https://example.com"])
def test_invalid_asset_paths(tmp_path, folder):
    with pytest.raises(ValueError):
        export_scene(make_scene(), tmp_path / "export", folder)
    assert not (tmp_path / "export").exists()
