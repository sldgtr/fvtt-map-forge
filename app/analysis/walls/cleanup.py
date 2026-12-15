"""Conservative geometry cleanup in original map pixels."""
from dataclasses import replace
from math import cos, hypot, radians

import cv2
import numpy as np

from app.analysis.models import checkpoint
from app.walls.wall_model import Wall


def length(wall):
    return hypot(wall.x2-wall.x1, wall.y2-wall.y1)


def bbox_pairs(walls, radius=0, cell_size=128):
    cells = {}
    seen = set()
    for i, wall in enumerate(walls):
        x1, x2 = sorted((wall.x1, wall.x2))
        y1, y2 = sorted((wall.y1, wall.y2))
        for x in range(int((x1-radius)//cell_size), int((x2+radius)//cell_size)+1):
            for y in range(int((y1-radius)//cell_size), int((y2+radius)//cell_size)+1):
                bucket = cells.setdefault((x, y), [])
                for j in bucket:
                    pair = (j, i)
                    if pair not in seen:
                        seen.add(pair)
                        yield pair
                bucket.append(i)


def merge_pair(first, second, angle, gap, tolerance=2):
    a, b = first.wall, second.wall
    if a.type != b.type:
        return None
    la, lb = length(a), length(b)
    ux, uy = (a.x2-a.x1)/la, (a.y2-a.y1)/la
    vx, vy = (b.x2-b.x1)/lb, (b.y2-b.y1)/lb
    if abs(ux*vx+uy*vy) < cos(radians(angle)):
        return None
    projected = sorted(((p[0]-a.x1)*ux+(p[1]-a.y1)*uy) for p in (b.a, b.b))
    if projected[0] > la+gap or projected[1] < -gap:
        return None
    points = np.array([a.a, a.b, b.a, b.b], float)
    center = points.mean(axis=0)
    _, _, axes = np.linalg.svd(points-center, full_matrices=False)
    direction = axes[0]
    perpendicular = axes[1]
    if max(abs((points-center) @ perpendicular)) > tolerance:
        return None
    positions = (points-center) @ direction
    low, high = center+positions.min()*direction, center+positions.max()*direction
    coords = tuple(round(float(v)) for v in (*low, *high))
    return replace(first, wall=Wall(*coords, type=a.type, id=a.id, properties=a.properties),
                   confidence=max(first.confidence, second.confidence),
                   evidence={**first.evidence, "merged": first.evidence.get("merged", 1)+second.evidence.get("merged", 1)})


def cleanup(candidates, settings, cancel=None):
    remaining = [c for c in candidates if length(c.wall) >= settings.min_length or c.evidence.get("method") == "cave_contour"]
    remaining.sort(key=lambda c: -length(c.wall))
    # Iterate until stable, without filling doorway-sized holes.
    while True:
        checkpoint(cancel)
        removed = set()
        for i, j in bbox_pairs([c.wall for c in remaining], 3):
            if i in removed or j in removed:
                continue
            merged = merge_pair(remaining[i], remaining[j], settings.merge_angle, min(2, settings.snap_distance))
            if merged:
                remaining[i] = merged
                removed.add(j)
        if not removed:
            return remaining
        remaining = [c for i, c in enumerate(remaining) if i not in removed]


def simplify_polyline(points, tolerance, closed=False):
    if len(points) < 3:
        return points
    return [tuple(map(float, p)) for p in cv2.approxPolyDP(np.array(points, np.float32), tolerance, closed).reshape(-1, 2)]
