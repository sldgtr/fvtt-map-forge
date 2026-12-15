"""Insert a door by replacing every overlapping blocking wall portion."""
from dataclasses import replace
from uuid import uuid4

from app.utils.geometry import distance


def insert_door(walls, door, tolerance=2):
    if door.type not in ("door", "secret"):
        raise ValueError("Expected a door or secret door")
    before, after = {}, {}
    for wall in walls.values():
        if wall.id == door.id:
            continue
        dx, dy = wall.x2-wall.x1, wall.y2-wall.y1
        size2 = dx*dx+dy*dy
        size = size2**0.5
        lateral = [abs((p[0]-wall.x1)*dy-(p[1]-wall.y1)*dx)/size for p in (door.a, door.b)]
        if max(lateral) > tolerance:
            continue
        positions = sorted((((p[0]-wall.x1)*dx+(p[1]-wall.y1)*dy)/size2, p) for p in (door.a, door.b))
        low, high = max(0, positions[0][0]), min(1, positions[1][0])
        if (high-low)*size < 0.5:
            continue
        before[wall.id] = wall
        remainders = []
        if low*size >= 1:
            remainders.append((wall.a, positions[0][1]))
        if (1-high)*size >= 1:
            remainders.append((positions[1][1], wall.b))
        for a, b in remainders:
            if distance(a, b) >= 1:
                piece = replace(wall, x1=a[0], y1=a[1], x2=b[0], y2=b[1], id=uuid4().hex[:16])
                after[piece.id] = piece
    after[door.id] = door
    return before, after
