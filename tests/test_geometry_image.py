import io

import pytest
from PIL import Image

from app.grid.grid_model import Grid
from app.image.image_loader import from_bytes, preview_rgb
from app.utils.geometry import ViewTransform


@pytest.mark.parametrize("scale", [0.01, 0.5, 1, 20])
def test_transform_round_trip(scale):
    transform = ViewTransform(scale, -91.5, 400)
    p = (731.25, 1982.75)
    assert transform.to_world(transform.to_screen(p)) == pytest.approx(p)


def test_preview_preserves_original_dimensions():
    data = io.BytesIO()
    Image.new("RGB", (4000, 1000)).save(data, "PNG")
    asset = from_bytes(data.getvalue())
    _, w, h = preview_rgb(asset, 1000)
    assert (asset.width, asset.height) == (4000, 1000)
    assert (w, h) == (1000, 250)


def test_grid_snap_and_serialization():
    grid = Grid(grid_size=80, offset_x=-17, offset_y=37)
    assert grid.snap((66, 112)) == (63, 117)
    assert Grid.from_dict(grid.to_dict()) == grid
