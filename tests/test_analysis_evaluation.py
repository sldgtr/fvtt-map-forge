from pathlib import Path

import pytest

from app.analysis.evaluation import evaluate
from app.analysis.models import AnalysisSettings
from app.analysis.pipeline import analyze
from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.walls.wall_model import Wall


@pytest.mark.parametrize("name", ["clean_dungeon","gridless","visible_grid","cave","ruins","furnished","scanned"])
def test_synthetic_regression_floor(name):
    import json
    root = Path("resources/evaluation")
    records = json.loads((root/"ground-truth.json").read_text(encoding="utf-8"))
    record = next(r for r in records if r["name"] == name)
    asset = load_image(root/record["file"])
    result = analyze(asset,AnalysisSettings.for_preset(record["preset"]),Grid.from_dict(record["grid"]))
    metrics = evaluate(result.candidates,[Wall.from_dict(w) for w in record["walls"]],[Wall.from_dict(w) for w in record["doors"]])
    assert metrics["wall_coverage"] >= 0.90
    assert metrics["false_positive_length_rate"] <= 0.15
    for candidate in result.candidates:
        for x,y in (candidate.wall.a,candidate.wall.b):
            assert type(x) is int and type(y) is int
            assert 0 <= x <= asset.width and 0 <= y <= asset.height
    if name == "cave":
        assert metrics["network"]["closed_regions"] == 1
        assert metrics["network"]["open_boundaries"] == 0
