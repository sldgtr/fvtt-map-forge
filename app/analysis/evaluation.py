"""Length-weighted coverage and false positives against authored geometry."""
import numpy as np

from app.analysis.walls.topology import network_diagnostics
from app.utils.geometry import distance


def sampled_match(source, target, tolerance=8):
    points, directions = [], []
    for wall in source:
        n = max(2, round(distance(wall.a,wall.b)/4))
        points.extend(np.linspace(wall.a,wall.b,n))
        vector = np.array(wall.b)-np.array(wall.a)
        directions.extend([vector/np.linalg.norm(vector)]*n)
    if not points:
        return None
    points, directions = np.array(points), np.array(directions)
    matched = np.zeros(len(points),bool)
    for wall in target:
        a, b = np.array(wall.a), np.array(wall.b)
        vector = b-a
        projection = np.clip((points-a)@vector/(vector@vector),0,1)
        nearest = a+projection[:,None]*vector
        close = np.linalg.norm(nearest-points,axis=1) <= tolerance
        aligned = abs(directions @ (vector/np.linalg.norm(vector))) >= np.cos(np.deg2rad(15))
        matched |= close & aligned
    return round(float(matched.mean()),4)


def evaluate(predicted, truth_walls, truth_doors, tolerance=8):
    walls = [c.wall for c in predicted if c.wall.type == "wall"]
    doors = [c.wall for c in predicted if c.wall.type != "wall"]
    coverage = sampled_match(truth_walls,walls,tolerance)
    precision = sampled_match(walls,truth_walls,tolerance)
    truth_nodes = {p for w in truth_walls+truth_doors for p in (w.a,w.b)}
    distances = [min(distance(p,q) for q in truth_nodes) for w in walls for p in (w.a,w.b)] if truth_nodes else []
    used, correct = set(), 0
    for door in doors:
        for index, expected in enumerate(truth_doors):
            error = min(max(distance(door.a,expected.a),distance(door.b,expected.b)),
                        max(distance(door.a,expected.b),distance(door.b,expected.a)))
            if error <= tolerance*2 and index not in used:
                used.add(index)
                correct += 1
                break
    return {"wall_coverage":coverage,"false_positive_length_rate":round(1-precision,4) if precision is not None else None,
            "endpoint_within_tolerance":round(float(np.mean(np.array(distances)<=tolerance)),4) if distances else None,
            "endpoint_median_error_px":round(float(np.median(distances)),2) if distances else None,
            "door_precision":round(correct/len(doors),4) if doors else None,
            "door_recall":round(correct/len(truth_doors),4) if truth_doors else None,
            "door_candidates":len(doors), "wall_segments":len(walls),
            "network":network_diagnostics(walls+doors)}
