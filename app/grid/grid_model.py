from dataclasses import asdict, dataclass
from typing import Any

from app.utils.geometry import Point


@dataclass(frozen=True)
class Grid:
    grid_type: str = "square"
    grid_size: int = 100
    offset_x: int = 0
    offset_y: int = 0
    distance: float = 5
    units: str = "ft"

    def __post_init__(self) -> None:
        if self.grid_type != "square":
            raise ValueError("当前版本仅支持方格网格。")
        if type(self.grid_size) is not int or not 10 <= self.grid_size <= 4096:
            raise ValueError("网格大小须为 10–4096 的整数。")
        if not all(type(v) is int and abs(v) <= 1_000_000 for v in (self.offset_x, self.offset_y)):
            raise ValueError("网格偏移须为整数像素。")
        if not 0 < self.distance <= 1_000_000:
            raise ValueError("每格距离须为正数。")

    def snap(self, point: Point) -> Point:
        return (round((point[0] - self.offset_x) / self.grid_size) * self.grid_size + self.offset_x,
                round((point[1] - self.offset_y) / self.grid_size) * self.grid_size + self.offset_y)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Grid":
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
