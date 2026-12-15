"""Single offline pipeline shared by whole-map and region analysis."""
import hashlib
from dataclasses import replace
from time import perf_counter

from app.analysis.cache import CACHE
from app.analysis.debug import debug_pixels, render_geometry
from app.analysis.doors.detector import detect_doors
from app.analysis.models import (
    DETECTOR_VERSION,
    MapAnalysisResult,
    checkpoint,
    settings_dict,
)
from app.analysis.terrain.detector import detect_cave
from app.analysis.walls.classifier import classify_candidates, reject_grid_mask
from app.analysis.walls.cleanup import cleanup
from app.analysis.walls.detector import detect
from app.analysis.walls.gaps import find_gaps
from app.analysis.walls.topology import network_diagnostics, reconstruct
from app.walls.wall_model import Wall


def analyze(asset, settings, grid=None, region=None, cancel=None, progress=None):
    timings = {}
    def stage(name, percent, function):
        checkpoint(cancel)
        if progress:
            progress(name, percent)
        start = perf_counter()
        value = function()
        timings[name] = round(perf_counter()-start, 4)
        checkpoint(cancel)
        return value
    prepared, cache_hit = stage("预处理", 5, lambda: CACHE.get(asset, settings, region, cancel))
    prepared = stage("抑制网格线", 15, lambda: reject_grid_mask(prepared, grid, settings.grid_influence))
    candidates = stage("提取结构", 25, lambda: detect_cave(prepared, settings, grid, cancel)
                       if settings.preset == "cave" else detect(prepared, settings, cancel))
    raw = render_geometry(prepared, candidates)
    limit_reached = len(candidates) >= 1800
    candidates = stage("评估结构", 40, lambda: candidates if settings.preset == "cave"
                       else classify_candidates(candidates, prepared, grid, settings, cancel))
    candidates = stage("清理几何", 55, lambda: cleanup(candidates, settings, cancel))
    candidates = stage("连接端点与交叉点", 65, lambda: reconstruct(candidates, settings.snap_distance, cancel))
    # Bounded endpoint extension can reach beyond a region edge. Normalize to
    # that edge before any candidate can enter the persisted scene model.
    normalized = []
    box = prepared.transform.region
    for candidate in candidates:
        points = [(round(max(box[0], min(box[2], x))), round(max(box[1], min(box[3], y))))
                  for x,y in (candidate.wall.a,candidate.wall.b)]
        if points[0] != points[1]:
            normalized.append(replace(candidate, wall=Wall(*points[0],*points[1], type=candidate.wall.type,
                                                          id=candidate.wall.id, properties=candidate.wall.properties)))
    candidates = normalized
    doors = stage("寻找可能的门", 80, lambda: detect_doors(candidates, prepared, settings, grid, cancel)) if settings.detect_doors else []
    candidates += doors
    diagnostics = network_diagnostics(c.wall for c in candidates)
    diagnostics["suspicious_gaps"] = len(stage("检查墙缝", 90, lambda: find_gaps((c.wall for c in candidates), settings.snap_distance, cancel=cancel)))
    diagnostics["proposal_limit_reached"] = limit_reached
    metadata = {"detectorVersion": DETECTOR_VERSION, "settings": settings_dict(settings),
                "imageWidth": asset.width, "imageHeight": asset.height,
                "imageHash": hashlib.sha256(asset.data).hexdigest(),
                "region": list(prepared.transform.region),
                "workingSize": [prepared.transform.width, prepared.transform.height],
                "grid": grid.to_dict() if grid else None, "timings": timings,
                "preprocessingCacheHit": cache_hit, "debugMaxDimension": 1600,
                "candidateLimit": 1800}
    if progress:
        progress("待审核", 100)
    return MapAnalysisResult(candidates, metadata, diagnostics,
                             {"grayscale": debug_pixels(prepared.gray), "edges": debug_pixels(prepared.edges),
                              "morphology": debug_pixels(prepared.mask), "candidates": raw,
                              "cleaned_walls": render_geometry(prepared, candidates),
                              "doors": render_geometry(prepared, doors)})
