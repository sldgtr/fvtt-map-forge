from dataclasses import asdict, dataclass, field
from threading import Event
from typing import Callable

from app.walls.wall_model import Wall

DETECTOR_VERSION = 2


class Cancelled(Exception):
    """A cooperative cancellation; partial results are never committed."""


def checkpoint(cancel: Event | None) -> None:
    if cancel is not None and cancel.is_set():
        raise Cancelled()


@dataclass(frozen=True)
class AnalysisSettings:
    preset: str = "dungeon"
    sensitivity: float = 0.5
    max_dimension: int = 2400
    min_length: float = 30.0  # all distances are original-image pixels
    snap_distance: float = 6.0
    grid_influence: float = 0.7
    merge_angle: float = 4.0
    simplify: float = 5.0
    edge_low: int = 50
    edge_high: int = 150
    adaptive: bool = False
    contrast: bool = False
    blur: int = 3
    morphology: int = 3
    door_sensitivity: float = 0.5
    detect_doors: bool = True

    def __post_init__(self):
        if self.preset not in ("dungeon", "cave", "digital", "scanned"):
            raise ValueError("Unknown analysis preset")
        for name in ("sensitivity", "grid_influence", "door_sensitivity"):
            if not 0 <= getattr(self, name) <= 1:
                raise ValueError(f"{name} must be between zero and one")
        if not 256 <= self.max_dimension <= 6000:
            raise ValueError("Analysis size must be 256–6000 px")
        if not (1 <= self.min_length <= 2000 and 0 <= self.snap_distance <= 100
                and 0 <= self.merge_angle <= 15 and 0.5 <= self.simplify <= 100):
            raise ValueError("Invalid geometry settings")
        if not 0 <= self.edge_low < self.edge_high <= 255:
            raise ValueError("Invalid edge thresholds")
        if self.blur not in (1, 3, 5, 7) or self.morphology not in (1, 3, 5, 7):
            raise ValueError("Filter sizes must be odd and between 1 and 7")

    @classmethod
    def for_preset(cls, name):
        return cls(**{
            "dungeon": {},
            "digital": {"preset": "digital", "blur": 1, "morphology": 1},
            "scanned": {"preset": "scanned", "contrast": True, "adaptive": True, "blur": 3},
            "cave": {"preset": "cave", "simplify": 8, "min_length": 15, "grid_influence": 0.1},
        }[name])

    @classmethod
    def from_dict(cls, data):
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass(frozen=True)
class ImageTransform:
    region: tuple[int, int, int, int]
    width: int
    height: int

    @property
    def sx(self):
        return (self.region[2] - self.region[0]) / self.width

    @property
    def sy(self):
        return (self.region[3] - self.region[1]) / self.height

    def original(self, x, y):
        return (round(self.region[0] + x * self.sx), round(self.region[1] + y * self.sy))

    def working(self, x, y):
        return (round((x - self.region[0]) / self.sx), round((y - self.region[1]) / self.sy))


@dataclass(frozen=True)
class Candidate:
    wall: Wall
    confidence: float = 0.5
    evidence: dict = field(default_factory=dict)

    def to_dict(self):
        return {"wall": self.wall.to_dict(), "confidence": self.confidence, "evidence": self.evidence}

    @classmethod
    def from_dict(cls, data):
        score = float(data["confidence"])
        if not 0 <= score <= 1:
            raise ValueError("Invalid candidate confidence")
        return cls(Wall.from_dict(data["wall"]), score, dict(data.get("evidence", {})))


@dataclass
class MapAnalysisResult:
    candidates: list[Candidate]
    metadata: dict
    diagnostics: dict = field(default_factory=dict)
    debug: dict = field(default_factory=dict, repr=False)

    def to_dict(self):
        return {"candidates": [c.to_dict() for c in self.candidates],
                "metadata": self.metadata, "diagnostics": self.diagnostics}

    @classmethod
    def from_dict(cls, data):
        candidates = data.get("candidates", [])
        if len(candidates) > 10000:
            raise ValueError("Too many analysis candidates")
        return cls([Candidate.from_dict(c) for c in candidates],
                   dict(data.get("metadata", {})), dict(data.get("diagnostics", {})))


Progress = Callable[[str, int], None]


def settings_dict(settings):
    return asdict(settings)
