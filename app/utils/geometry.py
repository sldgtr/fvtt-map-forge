"""All persistent geometry is measured in original image pixels."""
import math
from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class ViewTransform:
    scale: float = 1
    tx: float = 0
    ty: float = 0

    def __post_init__(self) -> None:
        if not math.isfinite(self.scale) or self.scale <= 0:
            raise ValueError("Scale must be positive and finite")

    def to_screen(self, p: Point) -> Point:
        return p[0] * self.scale + self.tx, p[1] * self.scale + self.ty

    def to_world(self, p: Point) -> Point:
        return (p[0] - self.tx) / self.scale, (p[1] - self.ty) / self.scale


def project_on_segment(p: Point, a: Point, b: Point) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return a
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / length2))
    return a[0] + t * dx, a[1] + t * dy


def distance(a: Point, b: Point) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
