import io
from dataclasses import replace
from threading import Event

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.analysis.models import AnalysisSettings, Cancelled, ImageTransform
from app.analysis.preprocessing import preprocess
from app.image.image_loader import from_bytes


def map_asset(size=(800, 600), grid=False):
    image = Image.new("RGB", size, "#eee8d8")
    draw = ImageDraw.Draw(image)
    if grid:
        for x in range(0, size[0], 50):
            draw.line((x, 0, x, size[1]), fill="#999999", width=1)
        for y in range(0, size[1], 50):
            draw.line((0, y, size[0], y), fill="#999999", width=1)
    draw.rectangle((100, 100, 700, 500), outline="#202020", width=12)
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return from_bytes(stream.getvalue())


def test_preprocessing_preserves_source_and_scales_region():
    asset = map_asset()
    before = asset.data
    settings = replace(AnalysisSettings(), max_dimension=256)
    prepared = preprocess(asset, settings, (100, 50, 701, 500))
    assert max(prepared.gray.shape) == 256
    assert prepared.transform.original(0, 0) == (100, 50)
    assert prepared.transform.original(prepared.transform.width, prepared.transform.height) == (701, 500)
    assert asset.data == before
    assert np.any(prepared.edges)


def test_transform_each_axis_and_cancel():
    transform = ImageTransform((101, 77, 1002, 777), 256, 199)
    for point in ((101, 77), (1002, 777), (600, 455)):
        actual = transform.original(*transform.working(*point))
        assert max(abs(a-b) for a, b in zip(actual, point)) <= 2
    cancel = Event()
    cancel.set()
    with pytest.raises(Cancelled):
        preprocess(map_asset(), AnalysisSettings(), cancel=cancel)


def test_thick_rectangle_produces_four_centerlines():
    from app.analysis.walls.detector import detect
    settings = AnalysisSettings()
    candidates = detect(preprocess(map_asset(), settings), settings)
    assert len(candidates) == 4
    assert all(c.evidence["parallel_edges"] for c in candidates)
    horizontal = [c.wall for c in candidates if c.wall.y1 == c.wall.y2]
    assert len(horizontal) == 2
    assert abs(horizontal[0].y1-106) <= 1
    assert abs(horizontal[1].y1-494) <= 1


def test_grid_rejection_preserves_overlapping_thick_walls():
    from app.analysis.pipeline import analyze
    from app.grid.grid_model import Grid
    result = analyze(map_asset(grid=True), AnalysisSettings(), Grid(grid_size=50))
    assert len(result.candidates) == 4
    assert all(c.confidence > 0.7 for c in result.candidates)


def test_classifier_penalizes_small_furniture():
    from app.analysis.models import Candidate
    from app.analysis.walls.classifier import classify_candidates
    from app.grid.grid_model import Grid
    from app.walls.wall_model import Wall
    small = [Candidate(Wall(*row), evidence={"thickness": 3, "support": 1}) for row in
             [(300,300,350,300), (350,300,350,350), (350,350,300,350), (300,350,300,300)]]
    prepared = preprocess(map_asset(), AnalysisSettings())
    assert not classify_candidates(small, prepared, Grid(grid_size=50), AnalysisSettings())


def test_cleanup_merges_fragments_without_closing_doorway():
    from app.analysis.models import Candidate
    from app.analysis.walls.cleanup import cleanup
    from app.walls.wall_model import Wall
    candidates = [Candidate(Wall(*row)) for row in [(100,100,150,101), (150,101,201,99),
                  (201,99,250,100), (250,100,201,99), (300,100,400,100), (600,100,602,100)]]
    result = cleanup(candidates, AnalysisSettings())
    assert len(result) == 2
    assert max(abs(c.wall.y1-100) for c in result) <= 1
    assert not any(c.wall.x1 < 275 < c.wall.x2 for c in result)


def test_topology_cross_t_and_parallel_safety():
    from app.analysis.models import Candidate
    from app.analysis.walls.topology import network_diagnostics, reconstruct
    from app.walls.wall_model import Wall
    rows = [(0,100,200,100), (100,0,100,200), (150,0,150,96)]
    result = reconstruct([Candidate(Wall(*row)) for row in rows], 6)
    walls = [c.wall for c in result]
    assert sum((100,100) in (w.a, w.b) for w in walls) == 4
    assert sum((150,100) in (w.a, w.b) for w in walls) == 3
    parallel = reconstruct([Candidate(Wall(0,10,100,10)), Candidate(Wall(0,14,100,14))], 6)
    assert len(parallel) == 2
    assert {c.wall.y1 for c in parallel} == {10, 14}
    rectangle = [Wall(*r) for r in [(0,0,100,0),(100,0,100,100),(100,100,0,100),(0,100,0,0)]]
    assert network_diagnostics(rectangle)["closed_regions"] == 1
    assert network_diagnostics(rectangle)["open_boundaries"] == 0


def test_gap_repair_endpoint_and_t_without_touching_doors():
    from app.analysis.walls.gaps import find_gaps, repair_gaps
    from app.walls.wall_model import Wall
    walls = [Wall(10,100,100,100), Wall(104,100,200,100),
             Wall(300,10,300,96), Wall(250,100,400,100), Wall(450,100,500,100,"door")]
    data = {w.id: w for w in walls}
    gaps = find_gaps(walls, 8)
    assert len(gaps) == 2
    before, after = repair_gaps(data, gaps)
    result = {k:w for k,w in data.items() if k not in before} | after
    assert not find_gaps(result.values(), 8)
    assert walls[-1] in result.values()
    assert len(result) == 6  # endpoint-to-interior repair splits the horizontal wall


@pytest.mark.parametrize("reverse", [False, True])
def test_door_insertion_cuts_overlapping_blockers(reverse):
    from app.walls.door_editor import insert_door
    from app.walls.wall_model import Wall
    wall = Wall(100,100,500,100)
    duplicate = Wall(100,100,500,100)
    door = Wall(320,100,250,100,"door") if reverse else Wall(250,100,320,100,"door")
    before, after = insert_door({w.id:w for w in (wall, duplicate)}, door)
    assert len(before) == 2
    for piece in after.values():
        if piece.type == "wall":
            assert max(piece.x1, piece.x2) <= 250 or min(piece.x1, piece.x2) >= 320
    assert door.id in after


def test_experimental_door_proposes_only_structural_opening():
    from app.analysis.doors.detector import detect_doors
    from app.analysis.models import Candidate
    from app.grid.grid_model import Grid
    from app.walls.wall_model import Wall
    prepared = preprocess(map_asset(), AnalysisSettings())
    structural = [Candidate(Wall(100,300,300,300),0.9), Candidate(Wall(360,300,700,300),0.9)]
    doors = detect_doors(structural, prepared, AnalysisSettings(), Grid(grid_size=50))
    assert len(doors) == 1
    assert doors[0].wall.a == (300,300) and doors[0].wall.b == (360,300)
    assert doors[0].confidence < 0.8


def test_cave_simplifies_boundary_without_duplicate_outlines():
    from app.analysis.pipeline import analyze
    from app.analysis.walls.topology import network_diagnostics
    image = Image.new("RGB", (800,600), "#252525")
    draw = ImageDraw.Draw(image)
    draw.ellipse((100,100,700,500), fill="#eeeeee")
    data = io.BytesIO()
    image.save(data,"PNG")
    result = analyze(from_bytes(data.getvalue()), AnalysisSettings.for_preset("cave"))
    assert 8 < len(result.candidates) < 80
    assert network_diagnostics(c.wall for c in result.candidates)["closed_regions"] == 1
    assert network_diagnostics(c.wall for c in result.candidates)["open_boundaries"] == 0


def test_cache_invalidation_budget_and_immutable_arrays():
    from app.analysis.cache import PreprocessCache
    cache = PreprocessCache(max_bytes=4_000_000, max_entries=1)
    asset, settings = map_asset(), AnalysisSettings()
    first, hit = cache.get(asset, settings)
    assert not hit
    assert cache.get(asset, settings)[1]
    assert not cache.get(asset, replace(settings, sensitivity=0.6))[1]
    assert not cache.get(asset, settings, (50,50,700,500))[1]
    assert cache.bytes <= cache.max_bytes and len(cache.entries) <= 1
    with pytest.raises(ValueError):
        first.mask[0,0] = 0
