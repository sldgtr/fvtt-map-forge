"""Replaceable local classifier; confidence is a review score, not probability."""
from dataclasses import replace
from math import hypot
from typing import Protocol

import cv2
import numpy as np

from app.analysis.models import checkpoint
from app.analysis.walls.cleanup import bbox_pairs


class GeometryClassifier(Protocol):
    def classify(self, candidate, image_region): ...


class HeuristicClassifier:
    def classify(self, candidate, image_region):
        evidence = candidate.evidence
        score = 0.25 + 0.18 * min(1, evidence["length"] / 250)
        score += 0.22 if evidence.get("parallel_edges") else 0
        score += 0.1 * evidence.get("support", 0)
        score += 0.12 * evidence.get("darkness", 0)
        score += 0.07 * min(2, evidence.get("connectivity", 0))
        score += 0.025 * evidence.get("grid_alignment", 0)
        for label, penalty in (("grid_pattern", 0.65), ("small_island", 0.65), ("border", 0.7)):
            if evidence.get(label):
                score -= penalty
        return replace(candidate, confidence=round(max(0.02, min(0.98, score)), 3))


def reject_grid_mask(prepared, grid, influence):
    """Remove repeating thin grid ink, restoring substantial overlapping structure."""
    if grid is None or influence <= 0:
        return prepared
    mask = prepared.mask.copy()
    t = prepared.transform
    strong = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    for axis, offset, scale, origin, extent in ((0, grid.offset_x, t.sx, t.region[0], mask.shape[1]),
                                                (1, grid.offset_y, t.sy, t.region[1], mask.shape[0])):
        step = grid.grid_size/scale
        start = ((offset-origin)/scale) % step
        positions = []
        for coordinate in np.arange(start, extent, step):
            p = round(coordinate)
            if p >= extent:
                continue
            line = mask[:, p] if axis == 0 else mask[p, :]
            thick = strong[:, p] if axis == 0 else strong[p, :]
            if np.mean(line > 0) > 0.65 and np.mean(thick > 0) < 0.35:
                positions.append(p)
        if len(positions) >= 3:
            for p in positions:
                if axis == 0:
                    mask[:, max(0, p-1):p+2] = strong[:, max(0, p-1):p+2]
                else:
                    mask[max(0, p-1):p+2, :] = strong[max(0, p-1):p+2, :]
    return replace(prepared, mask=mask)


def classify_candidates(candidates, prepared, grid, settings, cancel=None, classifier=None):
    classifier = classifier or HeuristicClassifier()
    count = len(candidates)
    neighbors = [set() for _ in candidates]
    # Proposals are capped; endpoint proximity also captures small furniture rings.
    for i, j in bbox_pairs([c.wall for c in candidates], 50):
        checkpoint(cancel)
        candidate = candidates[i]
        w = candidate.wall
        other = candidates[j]
        threshold = max(4, (candidate.evidence.get("thickness", 1)+other.evidence.get("thickness", 1))*0.8)
        if min(hypot(a[0]-b[0], a[1]-b[1]) for a in (w.a, w.b)
               for b in (other.wall.a, other.wall.b)) <= threshold:
            neighbors[i].add(j)
            neighbors[j].add(i)
    islands = set()
    visited = set()
    unit = grid.grid_size if grid else max(30, min(prepared.transform.region[2:])/12)
    for i in range(count):
        if i in visited:
            continue
        group, todo = set(), [i]
        while todo:
            k = todo.pop()
            if k in group:
                continue
            group.add(k)
            todo.extend(neighbors[k]-group)
        visited.update(group)
        points = [p for k in group for p in (candidates[k].wall.a, candidates[k].wall.b)]
        width = max(p[0] for p in points)-min(p[0] for p in points)
        height = max(p[1] for p in points)-min(p[1] for p in points)
        if max(width, height) < 2.2*unit and width*height < 3*unit**2:
            islands.update(group)
    output = []
    for i, candidate in enumerate(candidates):
        w = candidate.wall
        length = hypot(w.x2-w.x1, w.y2-w.y1)
        a, b = prepared.transform.working(*w.a), prepared.transform.working(*w.b)
        points = np.linspace(a, b, 30).round().astype(int)
        xs = points[:, 0].clip(0, prepared.gray.shape[1]-1)
        ys = points[:, 1].clip(0, prepared.gray.shape[0]-1)
        alignment = 0.0
        pattern = False
        if grid:
            horizontal = abs(w.y2-w.y1) < 2
            vertical = abs(w.x2-w.x1) < 2
            coordinate, offset = (w.y1, grid.offset_y) if horizontal else (w.x1, grid.offset_x)
            residual = abs((coordinate-offset+grid.grid_size/2) % grid.grid_size-grid.grid_size/2)
            alignment = settings.grid_influence if (horizontal or vertical) and residual < 3 else 0
            extent = prepared.transform.region[2]-prepared.transform.region[0] if horizontal else prepared.transform.region[3]-prepared.transform.region[1]
            pattern = bool(alignment and length > extent*0.7 and candidate.evidence.get("thickness", 1) <= 2.5)
        # Only physical map borders are penalized, not arbitrary region edges.
        margin = max(8, min(prepared.source_size)*0.01)
        border = (max(w.x1,w.x2) <= margin or max(w.y1,w.y2) <= margin
                  or min(w.x1,w.x2) >= prepared.source_size[0]-margin
                  or min(w.y1,w.y2) >= prepared.source_size[1]-margin)
        evidence = {**candidate.evidence, "length": round(length, 2), "connectivity": len(neighbors[i]),
                    "grid_alignment": alignment, "grid_pattern": pattern, "small_island": i in islands,
                    "border": border, "darkness": round(1-float(np.mean(prepared.gray[ys, xs]))/255, 3)}
        classified = classifier.classify(replace(candidate, evidence=evidence), prepared.gray)
        if classified.confidence >= 0.15 + (1-settings.sensitivity)*0.2:
            output.append(classified)
    return output
