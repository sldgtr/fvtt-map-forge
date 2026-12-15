import pytest

from app.walls.wall_model import Wall


@pytest.mark.parametrize("kind", ["wall", "door", "secret"])
def test_wall_roundtrip(kind):
    wall = Wall(1.25, 20, 300, 45.5, kind, properties={"future": {"value": True}})
    assert Wall.from_dict(wall.to_dict()) == wall


def test_unknown_wall_fields_survive():
    wall = Wall.from_dict({"x1": 1, "y1": 2, "x2": 4, "y2": 5, "futureVision": 20})
    assert Wall.from_dict(wall.to_dict()).properties["futureVision"] == 20


@pytest.mark.parametrize("coords", [(1, 2, 1, 2), (float("nan"), 0, 1, 2)])
def test_invalid_geometry_rejected(coords):
    with pytest.raises(ValueError):
        Wall(*coords)
