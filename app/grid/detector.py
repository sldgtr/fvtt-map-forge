"""First-pass square grid estimation from repeated evidence on BOTH axes.

Profiles average signed line contrast across the image, suppressing most isolated
artwork edges. Autocorrelation proposes a shared period, then folded profiles
recover phase. Scores measure periodic evidence, not a calibrated probability.
"""
import logging
from dataclasses import dataclass

import cv2
import numpy as np
from PIL import Image

from app.grid.grid_model import Grid
from app.image.image_loader import MapImage


@dataclass(frozen=True)
class GridEstimate:
    grid: Grid
    confidence: float
    explanation: str


def _profile(gray: np.ndarray, axis: int) -> np.ndarray:
    # Both dark and light thin grids are possible; average BEFORE abs to reward
    # lines that persist through artwork, rather than arbitrary local edges.
    a = gray.astype(np.float32)
    contrast = 2 * a - np.roll(a, 2, axis) - np.roll(a, -2, axis)
    profile = np.abs(contrast.mean(axis=1 - axis))
    profile[:4] = 0
    profile[-4:] = 0
    smooth = cv2.GaussianBlur(profile.reshape(1, -1), (0, 0), 7).ravel()
    return np.maximum(profile - smooth, 0)


def _correlation(profile: np.ndarray) -> np.ndarray:
    # A handful of thick architectural edges must not dominate faint grid lines.
    # Use a robust ceiling only when it is non-zero (very sparse clean grids).
    ceiling = float(np.percentile(profile, 97))
    if ceiling > 0.02:
        profile = np.minimum(profile, ceiling)
    p = profile - profile.mean()
    correlation = np.correlate(p, p, mode="full")[len(p) - 1:]
    if correlation[0] < 1e-8:
        return np.zeros_like(p)
    correlation /= correlation[0]
    return correlation * len(p) / np.arange(len(p), 0, -1)


def _phase(profile: np.ndarray, period: int) -> tuple[int, float]:
    bins = np.bincount(np.arange(len(profile)) % period, weights=profile, minlength=period)
    counts = np.bincount(np.arange(len(profile)) % period, minlength=period)
    bins /= np.maximum(counts, 1)
    phase = int(np.argmax(bins))
    # The second derivative produces a tall center plus two smaller side lobes.
    peaks = np.arange(phase, len(profile), period)
    peaks = peaks[(peaks > 4) & (peaks < len(profile) - 4)]
    threshold = float(np.median(profile) + 0.65 * np.std(profile))
    support = np.mean([max(profile[max(0, p - 1):p + 2]) > threshold for p in peaks]) if len(peaks) else 0
    return phase, float(support)


def detect_grid(asset: MapImage) -> GridEstimate:
    with asset.open() as image:
        image = image.convert("L")
        scale = min(1, 2400 / max(image.size))
        if scale < 1:
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.Resampling.LANCZOS)
        gray = np.asarray(image)
    # axis 1 varies x and is averaged down rows; axis 0 varies y.
    px, py = _profile(gray, 1), _profile(gray, 0)
    cx, cy = _correlation(px), _correlation(py)
    lower = max(5, round(10 * scale))
    upper = min(len(px) // 4, len(py) // 4, round(4096 * scale))
    if upper <= lower or max(float(px.max()), float(py.max())) < 0.05:
        return GridEstimate(Grid(), 0, "没有足够的重复线条证据，请手动设置。")
    scores = 0.6 * np.minimum(cx[:upper + 1], cy[:upper + 1]) + 0.2 * (cx[:upper + 1] + cy[:upper + 1])
    candidates = [p for p in range(lower, upper) if scores[p] >= scores[p - 1] and scores[p] >= scores[p + 1]]
    if not candidates:
        return GridEstimate(Grid(), 0, "未找到稳定周期，请手动设置。")
    maximum = max(float(scores[p]) for p in candidates)
    # Repeated grids also correlate at 2x, 3x... Prefer the first strong period.
    period = min(p for p in candidates if scores[p] >= max(maximum * 0.85, maximum - 0.08))
    ox, sx = _phase(px, period)
    oy, sy = _phase(py, period)
    confidence = float(np.clip(max(0, scores[period]) * min(sx, sy), 0, 1))
    grid = Grid(grid_size=max(10, round(period / scale)), offset_x=round(ox / scale), offset_y=round(oy / scale))
    explanation = ("两轴重复结构较稳定；请对照地图检查。" if confidence >= 0.65
                   else "重复结构不确定，可能识别到建筑纹理；请手动校准。")
    if scale < 1:
        explanation += " 大图使用缩小预览估算，可能有数像素误差。"
    logging.getLogger(__name__).info("Grid estimate %s confidence=%.3f", grid, confidence)
    return GridEstimate(grid, confidence, explanation)
