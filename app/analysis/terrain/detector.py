"""Simplified navigable cave contours, with one side of a thick outline retained."""
import cv2

from app.analysis.models import Candidate, checkpoint
from app.analysis.walls.cleanup import simplify_polyline
from app.walls.wall_model import Wall


def detect_cave(prepared, settings, grid=None, cancel=None):
    contours, hierarchy = cv2.findContours(prepared.mask, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return []
    hierarchy = hierarchy.reshape(-1, 4)
    scale = (prepared.transform.sx+prepared.transform.sy)/2
    unit = grid.grid_size if grid else 80
    area_minimum = max(100, (unit/scale)**2 * 1.5)
    tolerance = max(settings.simplify, unit*0.025)/scale
    result = []
    for i, contour in enumerate(contours):
        checkpoint(cancel)
        area = abs(cv2.contourArea(contour))
        if area < area_minimum:
            continue
        parent = int(hierarchy[i][3])
        # Prefer holes (light traversable space inside dark rock). If a closed
        # outline has such a hole, its outer edge is deliberately not traced.
        if parent < 0 and hierarchy[i][2] >= 0:
            continue
        x, y, width, height = cv2.boundingRect(contour)
        if parent < 0 and (width >= prepared.mask.shape[1]-2 or height >= prepared.mask.shape[0]-2):
            continue
        points = contour.reshape(-1, 2)
        epsilon = tolerance
        simplified = simplify_polyline(points, epsilon, True)
        while len(simplified) > 300:
            epsilon *= 1.25
            simplified = simplify_polyline(points, epsilon, True)
        originals = [prepared.transform.original(*p) for p in simplified]
        for a, b in zip(originals, originals[1:]+originals[:1]):
            if a != b:
                result.append(Candidate(Wall(*a, *b), 0.74 if parent >= 0 else 0.55,
                                        {"method": "cave_contour", "experimental": True,
                                         "contour_area": round(area*scale*scale), "raw_nodes": len(points),
                                         "simplified_nodes": len(originals), "simplification": epsilon*scale,
                                         "cave_interior": parent >= 0}))
        if len(result) >= 1800:
            break
    return result
