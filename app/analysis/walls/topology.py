"""Shared junction coordinates and planar-network diagnostics."""
from collections import Counter, defaultdict
from dataclasses import replace
from math import hypot

from app.analysis.models import checkpoint
from app.analysis.walls.cleanup import bbox_pairs, length
from app.walls.wall_model import Wall


def cross(a, b):
    return a[0]*b[1]-a[1]*b[0]


def intersection(a, b):
    u, v = (a.x2-a.x1, a.y2-a.y1), (b.x2-b.x1, b.y2-b.y1)
    denominator = cross(u, v)
    if abs(denominator) < 1e-8:
        return None
    offset = b.x1-a.x1, b.y1-a.y1
    t, s = cross(offset, v)/denominator, cross(offset, u)/denominator
    return t, s, (round(a.x1+t*u[0]), round(a.y1+t*u[1]))


def reconstruct(candidates, snap_distance, cancel=None):
    walls = [c.wall for c in candidates]
    cuts = [set() for _ in walls]
    changes = {}
    intersections = 0
    for i, j in bbox_pairs(walls, snap_distance):
        checkpoint(cancel)
        a, b = walls[i], walls[j]
        la, lb = length(a), length(b)
        hit = intersection(a, b)
        if hit:
            t, s, point = hit
            if (-snap_distance/la <= t <= 1+snap_distance/la
                    and -snap_distance/lb <= s <= 1+snap_distance/lb):
                cuts[i].add(point)
                cuts[j].add(point)
                intersections += 1
                if intersections > 5000:
                    raise ValueError("交叉结构过多，请缩小检测区域或提高最短墙段长度。")
        else:
            # Collinear endpoints may meet; parallel neighboring walls must not collapse.
            for ei, p in enumerate((a.a, a.b)):
                for ej, q in enumerate((b.a, b.b)):
                    distance = hypot(p[0]-q[0], p[1]-q[1])
                    lateral = abs(cross((q[0]-p[0], q[1]-p[1]), (a.x2-a.x1, a.y2-a.y1)))/la
                    if 0 < distance <= snap_distance and lateral <= 1:
                        point = (round((p[0]+q[0])/2), round((p[1]+q[1])/2))
                        changes[i, ei] = point
                        changes[j, ej] = point
    result, seen = [], set()
    for i, candidate in enumerate(candidates):
        wall = candidate.wall
        endpoints = [changes.get((i, e), p) for e, p in enumerate((wall.a, wall.b))]
        tolerance = max(snap_distance, candidate.evidence.get("thickness", 0)*0.65)
        # Visual strokes extend beyond corner centerlines. Trim those short tails.
        endpoints = [p for p in endpoints if not any(hypot(p[0]-q[0], p[1]-q[1]) <= tolerance for q in cuts[i])]
        points = set(endpoints) | cuts[i]
        points = sorted(points, key=lambda p: (p[0]-wall.x1)*(wall.x2-wall.x1)+(p[1]-wall.y1)*(wall.y2-wall.y1))
        for a, b in zip(points, points[1:]):
            if a == b:
                continue
            key = (*sorted((a, b)), wall.type)
            if key in seen:
                continue
            seen.add(key)
            new = Wall(*a, *b, type=wall.type, properties=wall.properties)
            result.append(replace(candidate, wall=new))
    return result


def network_diagnostics(walls):
    walls = list(walls)
    adjacency = defaultdict(set)
    degrees = Counter()
    edges = set()
    for wall in walls:
        edge = tuple(sorted((wall.a, wall.b)))
        if edge in edges:
            continue
        edges.add(edge)
        adjacency[wall.a].add(wall.b)
        adjacency[wall.b].add(wall.a)
        degrees.update((wall.a, wall.b))
    visited, components, open_components = set(), 0, 0
    for point in adjacency:
        if point in visited:
            continue
        components += 1
        todo, group = [point], set()
        while todo:
            p = todo.pop()
            if p in group:
                continue
            group.add(p)
            todo.extend(adjacency[p]-group)
        visited.update(group)
        open_components += any(degrees[p] == 1 for p in group)
    return {"closed_regions": max(0, len(edges)-len(adjacency)+components),
            "open_boundaries": sum(d == 1 for d in degrees.values()),
            "components": components, "open_components": open_components,
            "segments": len(walls), "nodes": len(adjacency)}
