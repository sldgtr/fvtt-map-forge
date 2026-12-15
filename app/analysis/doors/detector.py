from math import hypot

import cv2
import numpy as np

from app.analysis.models import Candidate, checkpoint
from app.analysis.walls.detector import support
from app.utils.geometry import distance
from app.walls.wall_model import Wall


def detect_doors(candidates, prepared, settings, grid=None, cancel=None):
    unit = grid.grid_size if grid else 80
    minimum, maximum = max(12, unit*0.3), unit*(1.0+settings.door_sensitivity)
    walls = [c.wall for c in candidates if c.wall.type == "wall" and c.confidence >= 0.5]
    proposals, seen = [], set()
    for i, first in enumerate(walls):
        checkpoint(cancel)
        u = np.array((first.x2-first.x1, first.y2-first.y1), float)
        u /= np.linalg.norm(u)
        for second in walls[i+1:]:
            v = np.array((second.x2-second.x1, second.y2-second.y1), float)
            v /= np.linalg.norm(v)
            if abs(float(u @ v)) < 0.995:
                continue
            a, b = min(((a, b) for a in (first.a, first.b) for b in (second.a, second.b)), key=lambda pair: distance(*pair))
            width = distance(a, b)
            if not minimum <= width <= maximum:
                continue
            displacement = np.array(b)-np.array(a)
            if abs(float(displacement[0]*u[1]-displacement[1]*u[0])) > 3:
                continue
            # A doorway extends out of both structural ends, never through overlap.
            far_a = first.b if a == first.a else first.a
            far_b = second.b if b == second.a else second.a
            if distance(far_a, b) <= width or distance(far_b, a) <= width:
                continue
            key = tuple(sorted((a, b)))
            if key in seen:
                continue
            seen.add(key)
            p, q = prepared.transform.working(*a), prepared.transform.working(*b)
            if support(prepared.mask, p, q) > 0.55:
                continue
            radius = max(6, round(width / prepared.transform.sx * 0.8))
            cx, cy = round((p[0]+q[0])/2), round((p[1]+q[1])/2)
            roi = prepared.edges[max(0,cy-radius):cy+radius+1, max(0,cx-radius):cx+radius+1]
            lines = cv2.HoughLinesP(roi, 1, np.pi/180, 10, minLineLength=max(6, radius//3), maxLineGap=2) if roi.size else None
            perpendicular = 0
            if lines is not None:
                for x1, y1, x2, y2 in lines.reshape(-1, 4):
                    vector = x2-x1, y2-y1
                    if abs(float(vector[0]*u[0]+vector[1]*u[1]))/max(1,hypot(*vector)) < 0.25:
                        perpendicular += 1
            confidence = min(0.78, 0.46 + 0.16*min(2, perpendicular))
            proposals.append(Candidate(Wall(*a, *b, type="door"), confidence,
                                        {"method": "structural_opening", "opening_width": width,
                                         "perpendicular_symbols": perpendicular, "experimental": True}))
    return proposals
