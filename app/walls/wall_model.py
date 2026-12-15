"""Persistent line segments with a small extension bag for future properties."""
import math
import uuid
from dataclasses import asdict, dataclass, field, replace
from typing import Any

from app.utils.geometry import Point

WALL_TYPES = ("wall", "door", "secret")


@dataclass(frozen=True)
class Wall:
    x1: float
    y1: float
    x2: float
    y2: float
    type: str = "wall"
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])
    properties: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.type not in WALL_TYPES:
            raise ValueError(f"未知墙段类型：{self.type}")
        if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in self.coordinates):
            raise ValueError("墙段坐标必须为有限数值。")
        if self.a == self.b:
            raise ValueError("墙段两端不能重合。")
        if not isinstance(self.id, str) or not self.id or len(self.id) > 128:
            raise ValueError("墙段标识无效。")

    @property
    def a(self) -> Point:
        return self.x1, self.y1

    @property
    def b(self) -> Point:
        return self.x2, self.y2

    @property
    def coordinates(self) -> tuple[float, float, float, float]:
        return self.x1, self.y1, self.x2, self.y2

    def with_endpoint(self, endpoint: int, p: Point) -> "Wall":
        return replace(self, **({"x1": p[0], "y1": p[1]} if endpoint == 0 else {"x2": p[0], "y2": p[1]}))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Wall":
        known = cls.__dataclass_fields__
        values = {k: v for k, v in data.items() if k in known}
        values["properties"] = dict(values.get("properties", {}))
        values["properties"].update({k: v for k, v in data.items() if k not in known})
        return cls(**values)
