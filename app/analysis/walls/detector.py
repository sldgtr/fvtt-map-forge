"""Morphological structural runs plus paired Hough edge proposals."""
from dataclasses import replace
from math import hypot

import cv2
import numpy as np

from app.analysis.models import Candidate, checkpoint
from app.walls.wall_model import Wall

MAX_PROPOSALS = 1800


def support(mask, a, b):
    points = np.linspace(a, b, max(8, min(256, round(hypot(b[0]-a[0], b[1]-a[1]))))).round().astype(int)
    points[:, 0] = points[:, 0].clip(0, mask.shape[1]-1)
    points[:, 1] = points[:, 1].clip(0, mask.shape[0]-1)
    return float(np.mean(mask[points[:, 1], points[:, 0]] > 0))


def explained(a, b, candidate, scale, overlap_fraction=0.75):
    wall = candidate.wall
    vector = np.array(wall.b)-np.array(wall.a)
    size = np.linalg.norm(vector)
    direction = vector/size
    points = np.array([a,b])-np.array(wall.a)
    lateral = np.abs(points[:,0]*direction[1]-points[:,1]*direction[0])
    positions = points @ direction
    overlap = min(size,max(positions))-max(0,min(positions))
    return max(lateral) <= candidate.evidence.get("thickness",1)/scale*0.85+2 and overlap >= hypot(b[0]-a[0],b[1]-a[1])*overlap_fraction


def detect(prepared, settings, cancel=None):
    scale = (prepared.transform.sx + prepared.transform.sy) / 2
    minimum = max(8, round(settings.min_length / scale))
    output = []
    mask = prepared.mask
    # Directional opening leaves the long body of thick walls, not two edges.
    for horizontal in (True, False):
        checkpoint(cancel)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (minimum, 1) if horizontal else (1, minimum))
        runs = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        count, labels, stats, _ = cv2.connectedComponentsWithStats(runs)
        for index in range(1, count):
            x, y, w, h, area = map(int, stats[index])
            length, thickness = (w, h) if horizontal else (h, w)
            if length < minimum or thickness > min(60, length / 3):
                continue
            # Median occupied cross-section rejects small spurs at T junctions.
            roi = labels[y:y+h, x:x+w] == index
            axis_counts = roi.sum(axis=0 if horizontal else 1)
            thickness = float(np.median(axis_counts[axis_counts > 0]))
            body = np.flatnonzero(axis_counts >= thickness*0.8)
            if not len(body):
                continue
            if horizontal:
                rows, _ = np.nonzero(roi)
                center = y + float(np.median(rows))
                a, b = (x+int(body[0]), center), (x+int(body[-1]), center)
            else:
                _, columns = np.nonzero(roi)
                center = x + float(np.median(columns))
                a, b = (center, y+int(body[0])), (center, y+int(body[-1]))
            evidence = {"method": "morphology_centerline", "thickness": thickness * scale,
                        "parallel_edges": thickness >= 3, "support": support(mask, a, b)}
            if a != b:
                output.append(Candidate(Wall(*a, *b), 0.6, evidence))
            if len(output) >= MAX_PROPOSALS:
                return to_original(output, prepared)

    checkpoint(cancel)
    structural_edges = cv2.bitwise_and(prepared.edges, cv2.dilate(mask, np.ones((3,3),np.uint8)))
    lines = cv2.HoughLinesP(structural_edges, 1, np.pi/360, max(15, minimum//2),
                            minLineLength=minimum, maxLineGap=2)
    if lines is not None:
        # Hough complements axis runs where texture swallowed a connected component.
        diagonal = []
        for row in lines.reshape(-1, 4):
            a, b = np.array(row[:2], float), np.array(row[2:], float)
            direction = b-a
            length = np.linalg.norm(direction)
            if any(explained(a,b,c,scale) for c in output):
                continue
            if direction[0] < 0:
                a, b, direction = b, a, -direction
            diagonal.append((a, b, direction/length, length))
        diagonal.sort(key=lambda row: -row[3])
        diagonal = diagonal[:700]
        used = set()
        for i, (a, b, direction, length) in enumerate(diagonal):
            checkpoint(cancel)
            if i in used:
                continue
            normal = np.array([-direction[1], direction[0]])
            best = None
            for j in range(i+1, len(diagonal)):
                if j in used:
                    continue
                c, d, other, _ = diagonal[j]
                if abs(float(np.dot(direction, other))) < 0.998:
                    continue
                separation = abs(float(np.dot(c-a, normal)))
                start = max(0., min(float(np.dot(c-a, direction)), float(np.dot(d-a, direction))))
                end = min(length, max(float(np.dot(c-a, direction)), float(np.dot(d-a, direction))))
                if not (2 <= separation <= 40 and end-start >= 0.6*length):
                    continue
                offset = normal * float(np.dot(c-a, normal)) / 2
                p, q = a+direction*start+offset, a+direction*end+offset
                if support(mask, p, q) >= 0.8 and (best is None or separation < best[0]):
                    best = (separation, j, p, q)
            if best:
                thickness, j, p, q = best
                used.add(j)
                # Extend a centerline through observed wall ink at truncated Hough
                # ends, within a thickness-based bound, before junction cleanup.
                ends = []
                for point, sign in ((p,-1), (q,1)):
                    end = point.copy()
                    for step in range(1, round(thickness*2)+3):
                        probe = point+direction*step*sign
                        px, py = map(round, probe)
                        if not (0 <= px < mask.shape[1] and 0 <= py < mask.shape[0]) or mask[py,px] == 0:
                            break
                        end = probe
                    ends.append(end)
                p, q = ends
                output.append(Candidate(Wall(*p, *q), 0.65,
                                        {"method": "paired_hough", "parallel_edges": True,
                                         "thickness": thickness*scale, "support": support(mask, p, q)}))
            elif length >= minimum*2:
                output.append(Candidate(Wall(*a, *b), 0.35,
                                        {"method": "single_edge", "parallel_edges": False,
                                         "thickness": scale, "support": support(mask, a, b)}))
            if len(output) >= MAX_PROPOSALS:
                break
    # Discard leftover visual edges already explained by a paired centerline.
    paired = [c for c in output if c.evidence.get("method") == "paired_hough"]
    filtered = []
    for c in output:
        duplicate = False
        if c.evidence.get("method") == "single_edge":
            for center in paired:
                if explained(c.wall.a,c.wall.b,center,scale,0.6):
                    duplicate = True
                    break
        if not duplicate:
            filtered.append(c)
    return to_original(filtered, prepared)


def to_original(candidates, prepared):
    result = []
    for candidate in candidates:
        a = prepared.transform.original(*candidate.wall.a)
        b = prepared.transform.original(*candidate.wall.b)
        if a != b:
            result.append(replace(candidate, wall=Wall(*a, *b)))
    return result
