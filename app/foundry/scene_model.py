"""Version-neutral immutable input to export adapters."""
from copy import deepcopy
from dataclasses import dataclass

from app.grid.grid_model import Grid
from app.image.image_loader import MapImage
from app.project.project_model import Project
from app.walls.wall_model import Wall


@dataclass(frozen=True)
class SceneNote:
    id: str
    label: str
    x: float
    y: float
    journal_id: str
    page_id: str


@dataclass(frozen=True)
class SceneModel:
    name: str
    image: MapImage
    grid: Grid
    walls: tuple[Wall, ...]
    notes: tuple[SceneNote, ...] = ()
    journal_id: str = ""

    @classmethod
    def from_project(cls, project: Project) -> "SceneModel":
        project.validate()
        return cls(project.name, project.image, project.grid, tuple(deepcopy(list(project.walls.values()))))
