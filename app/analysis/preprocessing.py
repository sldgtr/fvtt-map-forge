"""Derived working images; the original compressed map is never altered."""
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from app.analysis.models import ImageTransform, checkpoint


@dataclass
class PreparedImage:
    rgb: np.ndarray
    gray: np.ndarray
    edges: np.ndarray
    mask: np.ndarray
    transform: ImageTransform
    source_size: tuple[int, int]


def preprocess(asset, settings, region=None, cancel=None):
    checkpoint(cancel)
    box = tuple(region or (0, 0, asset.width, asset.height))
    x1, y1, x2, y2 = box
    if not (0 <= x1 < x2 <= asset.width and 0 <= y1 < y2 <= asset.height):
        raise ValueError("Analysis region is outside the map")
    with asset.open() as source:
        # Crop before scaling: a small region keeps local detail on a huge map.
        work = source.crop(box)
        # Bound area as well as edge length for square maps and high settings.
        factor = min(1, settings.max_dimension/max(work.size), (10_000_000/(work.width*work.height))**0.5)
        work.thumbnail((max(1, round(work.width*factor)), max(1, round(work.height*factor))), Image.Resampling.LANCZOS)
        rgba = work.convert("RGBA")
        backdrop = Image.new("RGBA", rgba.size, "white")
        backdrop.alpha_composite(rgba)
        rgb = np.array(backdrop.convert("RGB"))
    checkpoint(cancel)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    enhanced = cv2.createCLAHE(2.0, (8, 8)).apply(gray) if settings.contrast else gray
    blurred = cv2.GaussianBlur(enhanced, (settings.blur, settings.blur), 0)
    if settings.adaptive:
        mask = cv2.adaptiveThreshold(blurred, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                    cv2.THRESH_BINARY_INV, 41, 9)
    else:
        threshold, _ = cv2.threshold(blurred, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)
        cutoff = min(205, threshold + (settings.sensitivity - 0.5) * 65)
        mask = (blurred <= max(8, cutoff)).astype(np.uint8) * 255
    kernel = np.ones((settings.morphology, settings.morphology), np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    edges = cv2.Canny(blurred, settings.edge_low, settings.edge_high)
    checkpoint(cancel)
    return PreparedImage(rgb, gray, edges, mask, ImageTransform(box, rgb.shape[1], rgb.shape[0]), (asset.width, asset.height))
