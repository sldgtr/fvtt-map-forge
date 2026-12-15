from app.grid.grid_model import Grid
from app.walls.wall_editor import nearest_wall, snap_point, split_wall
from app.walls.wall_model import Wall


def test_snap_prioritizes_near_endpoint_and_obeys_tolerance():
    wall = Wall(94, 97, 200, 200)
    assert snap_point((98, 98), [wall], Grid(), 12, True, True) == wall.a
    assert snap_point((98, 98), [], Grid(), 12, True, True) == (100, 100)
    assert snap_point((47, 44), [], Grid(), 12, True, True) == (47, 44)


def test_split_preserves_type_and_properties():
    wall = Wall(10, 20, 110, 20, "secret", properties={"future": 42})
    a, b = split_wall(wall, (60, 44))
    assert a.b == b.a == (60, 20)
    assert a.a == wall.a and b.b == wall.b
    assert a.id != b.id
    assert b.type == "secret" and b.properties == wall.properties


def test_nearest_wall():
    walls = [Wall(0, 0, 100, 0), Wall(0, 40, 100, 40)]
    assert nearest_wall((20, 39), walls, 5) == walls[1]
    assert nearest_wall((20, 20), walls, 5) is None
