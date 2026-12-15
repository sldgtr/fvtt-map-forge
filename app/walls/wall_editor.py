"""Pure geometry used by the editor and tests."""
import uuid
from collections.abc import Iterable
from dataclasses import replace

from app.grid.grid_model import Grid
from app.utils.geometry import Point, distance, project_on_segment
from app.walls.wall_model import Wall


def nearest_wall(point: Point, walls: Iterable[Wall], tolerance: float) -> Wall | None:
    best, best_distance = None, tolerance
    for wall in walls:
        d = distance(point, project_on_segment(point, wall.a, wall.b))
        if d <= best_distance:
            best, best_distance = wall, d
    return best


def snap_point(point: Point, walls: Iterable[Wall], grid: Grid, tolerance: float,
               endpoints: bool, intersections: bool, exclude: str | None = None) -> Point:
    closest, radius = None, tolerance
    if endpoints:
        for wall in walls:
            if wall.id == exclude:
                continue
            for endpoint in (wall.a, wall.b):
                d = distance(point, endpoint)
                if d <= radius:
                    closest, radius = endpoint, d
    if closest is not None:
        return closest
    candidate = grid.snap(point)
    if intersections and distance(point, candidate) <= tolerance:
        return candidate
    return point


def split_wall(wall: Wall, point: Point) -> tuple[Wall, Wall]:
    p = project_on_segment(point, wall.a, wall.b)
    p = (round(p[0]), round(p[1]))
    if min(distance(p, wall.a), distance(p, wall.b)) < 0.01:
        raise ValueError("拆分位置太靠近端点。")
    return replace(wall, x2=p[0], y2=p[1]), replace(wall, id=uuid.uuid4().hex[:16], x1=p[0], y1=p[1])
