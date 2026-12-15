"""Bounded working-resolution debug artifacts; JSON excludes raster caches."""
import json
from dataclasses import replace
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def render_geometry(prepared, candidates):
    canvas = debug_pixels(prepared.rgb).copy()
    transform = replace(prepared.transform, width=canvas.shape[1], height=canvas.shape[0])
    for candidate in candidates:
        wall = candidate.wall
        color = (255, 165, 30) if wall.type != "wall" else (30, 210, 160)
        cv2.line(canvas, transform.working(*wall.a), transform.working(*wall.b), color, 2)
    return canvas


def debug_pixels(pixels):
    factor = min(1, 1600/max(pixels.shape[:2]))
    if factor == 1:
        return pixels
    return cv2.resize(pixels, (round(pixels.shape[1]*factor), round(pixels.shape[0]*factor)), interpolation=cv2.INTER_AREA)


def export_debug(result, directory):
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    for name, pixels in result.debug.items():
        if isinstance(pixels, np.ndarray):
            Image.fromarray(pixels).save(target / f"{name}.png")
    (target / "analysis.json").write_text(json.dumps(result.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
