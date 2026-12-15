"""Common affine map/grid/wall transform used by every output format."""
import math
from dataclasses import asdict, dataclass

from app.foundry.scene_model import SceneModel
from app.image.image_loader import MAX_PIXELS
from app.utils.geometry import Point


@dataclass(frozen=True)
class Alignment:
    scale: int
    left: int
    top: int
    width: int
    height: int
    grid_size: int
    original_width: int
    original_height: int

    def point(self, p: Point) -> Point:
        return p[0] * self.scale + self.left, p[1] * self.scale + self.top

    def inverse(self, p: Point) -> Point:
        return (p[0] - self.left) / self.scale, (p[1] - self.top) / self.scale

    @property
    def unchanged(self) -> bool:
        return self.scale == 1 and self.left == self.top == 0 and self.width == self.original_width and self.height == self.original_height

    def to_dict(self) -> dict:
        return asdict(self)


def alignment_for(scene: SceneModel, minimum_grid_size: int = 20) -> Alignment:
    # Official CONST.GRID_MIN_SIZE is 20 in both supported versions (13 and 14).
    scale = max(1, math.ceil(minimum_grid_size / scene.grid.grid_size))
    size = scene.grid.grid_size * scale
    left = (-scene.grid.offset_x * scale) % size
    top = (-scene.grid.offset_y * scale) % size
    width = math.ceil((scene.image.width * scale + left) / (2 * size)) * (2 * size)
    height = math.ceil((scene.image.height * scale + top) / (2 * size)) * (2 * size)
    if width * height > MAX_PIXELS:
        raise ValueError("对齐后的导出图超过 1.5 亿像素，请先裁剪地图。")
    return Alignment(scale, left, top, width, height, size, scene.image.width, scene.image.height)
