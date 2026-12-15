"""Conservative leak suggestions for accepted geometry, including T junctions."""
from dataclasses import dataclass

import numpy as np

from app.analysis.models import checkpoint
from app.analysis.walls.topology import intersection
from app.utils.geometry import distance, project_on_segment
from app.walls.wall_editor import split_wall


@dataclass(frozen=True)
class Gap:
    first: str
    endpoint: int
    second: str
    other_endpoint: int | None
    a: tuple
    b: tuple
    confidence: float

    @property
    def key(self):
        return str(tuple(sorted((self.a, self.b))))


def find_gaps(walls, maximum=8, ignored=(), cancel=None):
    walls = list(walls)
    if maximum <= 0:
        return []
    bounds = np.array([(min(w.x1,w.x2),min(w.y1,w.y2),max(w.x1,w.x2),max(w.y1,w.y2)) for w in walls])
    candidates, seen = [], set()
    for wall in walls:
        checkpoint(cancel)
        if wall.type != "wall":
            continue
        for endpoint, p in enumerate((wall.a, wall.b)):
            nearby = np.flatnonzero((bounds[:,0] <= p[0]+maximum) & (bounds[:,2] >= p[0]-maximum)
                                    & (bounds[:,1] <= p[1]+maximum) & (bounds[:,3] >= p[1]-maximum))
            neighbors = [walls[index] for index in nearby]
            if any(other.id != wall.id and distance(p, project_on_segment(p, other.a, other.b)) < 0.1 for other in neighbors):
                continue
            opposite = wall.b if endpoint == 0 else wall.a
            vx, vy = p[0]-opposite[0], p[1]-opposite[1]
            for other in neighbors:
                if other.id == wall.id or other.type != "wall":
                    continue
                q = project_on_segment(p, other.a, other.b)
                d = distance(p, q)
                if not 0.5 <= d <= maximum:
                    continue
                alignment = ((q[0]-p[0])*vx+(q[1]-p[1])*vy)/(d*distance(p, opposite))
                if alignment < 0.45:
                    continue
                oe = 0 if distance(q, other.a) < 0.1 else 1 if distance(q, other.b) < 0.1 else None
                if oe is not None:
                    far = other.b if oe == 0 else other.a
                    outgoing = ((p[0]-q[0])*(q[0]-far[0])+(p[1]-q[1])*(q[1]-far[1]))/(d*distance(q, far))
                    if outgoing < 0.4:
                        continue
                gap = Gap(wall.id, endpoint, other.id, oe, p, q,
                          0.92 if d <= min(6, maximum) and alignment > 0.7 else 0.65)
                if gap.key not in seen and gap.key not in ignored:
                    seen.add(gap.key)
                    candidates.append(gap)
    return sorted(candidates, key=lambda gap: distance(gap.a, gap.b))


def repair_gaps(walls, gaps):
    result = dict(walls)
    touched = set()
    for gap in gaps:
        if gap.first in touched or gap.second in touched:
            continue
        first, second = result.get(gap.first), result.get(gap.second)
        if first is None or second is None:
            continue
        if (first.a, first.b)[gap.endpoint] != gap.a:
            continue
        if gap.other_endpoint is None:
            point = tuple(round(v) for v in gap.b)
            if point in (first.a, first.b) or point in (second.a, second.b):
                continue
            pieces = split_wall(second, point)
            result.pop(second.id)
            result.update({w.id: w for w in pieces})
        else:
            hit = intersection(first, second)
            point = hit[2] if hit and max(distance(hit[2], gap.a), distance(hit[2], gap.b)) <= distance(gap.a, gap.b)*1.5 else tuple(round((a+b)/2) for a, b in zip(gap.a, gap.b))
            if point == (second.b if gap.other_endpoint == 0 else second.a):
                continue
            result[second.id] = second.with_endpoint(gap.other_endpoint, point)
        if point == (first.b if gap.endpoint == 0 else first.a):
            continue
        result[first.id] = first.with_endpoint(gap.endpoint, point)
        touched.update((first.id, second.id))
    before = {k: w for k, w in walls.items() if result.get(k) != w}
    after = {k: w for k, w in result.items() if walls.get(k) != w}
    return before, after
