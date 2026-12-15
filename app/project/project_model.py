"""Editor document. Geometry has no dependency on Qt or Foundry versions."""
from dataclasses import dataclass, field
from typing import Any

from app.grid.grid_model import Grid
from app.image.image_loader import MapImage
from app.walls.wall_model import Wall


@dataclass
class Project:
    name: str
    image: MapImage
    grid: Grid = field(default_factory=Grid)
    walls: dict[str, Wall] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    version: int = 1

    def validate(self) -> None:
        if self.version != 1:
            raise ValueError(f"不支持项目版本 {self.version}，请使用较新版程序。")
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("项目名称不能为空。")
        for key, wall in self.walls.items():
            if key != wall.id:
                raise ValueError("墙段标识不一致。")
            if not (0 <= wall.x1 <= self.image.width and 0 <= wall.x2 <= self.image.width
                    and 0 <= wall.y1 <= self.image.height and 0 <= wall.y2 <= self.image.height):
                raise ValueError("墙段位于地图范围外。")
