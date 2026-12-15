import io

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.grid.detector import detect_grid
from app.image.image_loader import from_bytes, load_image
from scripts.create_fixtures import make_map


@pytest.mark.parametrize("size,offset,faint,occluded", [
    (80, (23, 37), False, False), (64, (11, 19), True, True), (100, (31, 47), True, False),
])
def test_synthetic_grids(tmp_path, size, offset, faint, occluded):
    path = tmp_path / "grid.jpg"
    make_map(path, size, offset, faint, occluded)
    estimate = detect_grid(load_image(path))
    assert abs(estimate.grid.grid_size - size) <= 1
    assert abs(estimate.grid.offset_x - offset[0]) <= 2
    assert abs(estimate.grid.offset_y - offset[1]) <= 2
    # Faint grids need a useful estimate, not a misleading high confidence score.
    assert estimate.confidence >= 0.3


@pytest.mark.parametrize("noise", [False, True])
def test_no_grid_has_low_confidence(noise):
    array = np.random.default_rng(42).integers(0, 255, (640, 800), dtype=np.uint8) if noise else np.full((640, 800), 200, np.uint8)
    out = io.BytesIO()
    Image.fromarray(array).save(out, "PNG")
    assert detect_grid(from_bytes(out.getvalue())).confidence < 0.3


def test_clean_grid_phase_is_center_line_not_edge_lobe():
    image = Image.new("RGB", (800, 640), (210, 205, 185))
    draw = ImageDraw.Draw(image)
    for x in range(23, 800, 80):
        draw.line((x, 0, x, 640), fill=(100, 100, 100))
    for y in range(37, 640, 80):
        draw.line((0, y, 800, y), fill=(100, 100, 100))
    output = io.BytesIO()
    image.save(output, "PNG")
    grid = detect_grid(from_bytes(output.getvalue())).grid
    assert (grid.grid_size, grid.offset_x, grid.offset_y) == (80, 23, 37)
