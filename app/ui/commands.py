"""Undo stores affected objects only, never full application snapshots."""
from PySide6.QtGui import QUndoCommand

from app.grid.grid_model import Grid


class WallCommand(QUndoCommand):
    def __init__(self, view, before: dict, after: dict, label: str) -> None:
        super().__init__(label)
        self.view, self.before, self.after = view, dict(before), dict(after)

    def redo(self) -> None:
        self.view.apply_walls(self.before, self.after)

    def undo(self) -> None:
        self.view.apply_walls(self.after, self.before)


class GridCommand(QUndoCommand):
    def __init__(self, view, before: Grid, after: Grid) -> None:
        super().__init__("调整网格")
        self.view, self.before, self.after = view, before, after

    def redo(self) -> None:
        self.view.set_grid(self.after)

    def undo(self) -> None:
        self.view.set_grid(self.before)


class CropCommand(QUndoCommand):
    """Retains compressed old/new images and the geometry affected by a crop."""
    def __init__(self, view, after: tuple) -> None:
        super().__init__("裁剪地图")
        self.view = view
        project = view.project
        self.before = (project.image, project.grid, dict(project.walls))
        self.analysis_before = project.metadata.get("analysis")
        self.after = after

    def apply(self, state: tuple) -> None:
        project = self.view.project
        project.image, project.grid, walls = state
        project.walls = dict(walls)
        self.view.set_project(project)

    def redo(self) -> None:
        self.view.project.metadata.pop("analysis", None)
        self.apply(self.after)

    def undo(self) -> None:
        if self.analysis_before is not None:
            self.view.project.metadata["analysis"] = self.analysis_before
        self.apply(self.before)
