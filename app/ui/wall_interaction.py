"""Mouse gesture state; completed gestures produce small model deltas."""
from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen

from app.utils.geometry import distance, project_on_segment
from app.walls.door_editor import insert_door
from app.walls.wall_editor import nearest_wall, snap_point, split_wall
from app.walls.wall_model import Wall


class WallInteraction:
    def __init__(self, view) -> None:
        self.view = view
        self.chain_start = None
        self.preview = None
        self.drag = None
        self.door_drag = None
        self.snap_endpoints = True
        self.snap_grid = True

    @property
    def walls(self) -> dict[str, Wall]:
        return self.view.project.walls if self.view.project else {}

    @property
    def tolerance(self) -> float:
        return 12 / self.view.transform().m11()

    def point(self, event, exclude=None):
        q = self.view.mapToScene(event.position().toPoint())
        p = (q.x(), q.y())
        if not event.modifiers() & Qt.KeyboardModifier.AltModifier:
            p = snap_point(p, self.walls.values(), self.view.grid, self.tolerance,
                           self.snap_endpoints, self.snap_grid, exclude)
        asset = self.view.asset
        # Foundry walls require integer pixels. Quantize gestures in model space,
        # so ordinary editor walls export without any additional coordinate loss.
        return round(max(0, min(asset.width, p[0]))), round(max(0, min(asset.height, p[1])))

    def press(self, event) -> bool:
        if not self.view.project or self.view.mode not in ("select", "wall", "door", "secret", "insert_door"):
            return False
        if event.button() == Qt.MouseButton.RightButton:
            self.cancel()
            return True
        if event.button() != Qt.MouseButton.LeftButton:
            return False
        q = self.view.mapToScene(event.position().toPoint())
        if not self.view.in_map(q):
            return True
        point = self.point(event)
        if self.view.mode == "insert_door":
            hit = nearest_wall((q.x(), q.y()), self.walls.values(), self.tolerance)
            if hit:
                self.door_drag = hit
                self.chain_start = tuple(round(v) for v in project_on_segment((q.x(), q.y()), hit.a, hit.b))
                self._preview(self.chain_start)
            return True
        if self.view.mode != "select":
            if self.chain_start is not None and distance(self.chain_start, point) > 0.01:
                wall = Wall(*self.chain_start, *point, type=self.view.mode)
                self.view.walls_requested.emit({}, {wall.id: wall}, "添加墙段")
            self.chain_start = point
            self._preview(point)
            return True
        if not self.view.wall_layer.visible:
            return True
        raw = (q.x(), q.y())
        for key in self.view.wall_layer.selected:
            wall = self.walls[key]
            for endpoint, p in enumerate((wall.a, wall.b)):
                if distance(raw, p) <= self.tolerance:
                    self.drag = (wall, endpoint)
                    return True
        hit = nearest_wall(raw, self.walls.values(), self.tolerance)
        selected = set(self.view.wall_layer.selected) if event.modifiers() & Qt.KeyboardModifier.ControlModifier else set()
        if hit:
            if hit.id in selected:
                selected.remove(hit.id)
            else:
                selected.add(hit.id)
        self.view.wall_layer.select(selected, self.walls)
        self.view.selection_changed.emit(len(selected))
        return True

    def move(self, event) -> bool:
        if self.door_drag:
            q = self.view.mapToScene(event.position().toPoint())
            self._preview(project_on_segment((q.x(), q.y()), self.door_drag.a, self.door_drag.b))
            return True
        if self.drag:
            wall, endpoint = self.drag
            p = self.point(event, wall.id)
            if distance(p, wall.b if endpoint == 0 else wall.a) > 0.01:
                # Preview only changes the line item, not document geometry.
                self.view.wall_layer.items[wall.id].setLine(*wall.with_endpoint(endpoint, p).coordinates)
            return True
        if self.chain_start is not None:
            self._preview(self.point(event))
            return True
        return False

    def release(self, event) -> bool:
        if self.door_drag and event.button() == Qt.MouseButton.LeftButton:
            wall = self.door_drag
            q = self.view.mapToScene(event.position().toPoint())
            point = tuple(round(v) for v in project_on_segment((q.x(), q.y()), wall.a, wall.b))
            if distance(self.chain_start, point) >= 2:
                door = Wall(*self.chain_start, *point, type="door")
                before, after = insert_door(self.walls, door)
                self.view.walls_requested.emit(before, after, "在墙上插入门")
            self.cancel()
            return True
        if self.drag and event.button() == Qt.MouseButton.LeftButton:
            wall, endpoint = self.drag
            self.drag = None
            p = self.point(event, wall.id)
            if distance(p, wall.b if endpoint == 0 else wall.a) > 0.01:
                updated = wall.with_endpoint(endpoint, p)
                self.view.walls_requested.emit({wall.id: wall}, {wall.id: updated}, "移动端点")
            self.view.wall_layer.sync(self.walls, {wall.id})
            return True
        return False

    def _preview(self, point) -> None:
        if self.preview is None:
            pen = QPen(QColor("#eafaff"), 1, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            self.preview = self.view.scene().addLine(0, 0, 0, 0, pen)
            self.preview.setZValue(30)
        self.preview.setLine(*self.chain_start, *point)

    def cancel(self) -> None:
        self.chain_start = None
        self.door_drag = None
        if self.preview is not None:
            self.view.scene().removeItem(self.preview)
            self.preview = None
        if self.drag:
            wall, _ = self.drag
            self.drag = None
            self.view.wall_layer.sync(self.walls, {wall.id})

    def delete_selected(self) -> None:
        old = {key: self.walls[key] for key in self.view.wall_layer.selected if key in self.walls}
        if old:
            self.view.walls_requested.emit(old, {}, "删除墙段")

    def convert_selected(self, kind: str) -> None:
        old = {key: self.walls[key] for key in self.view.wall_layer.selected if self.walls[key].type != kind}
        if old:
            self.view.walls_requested.emit(old, {k: replace(w, type=kind) for k, w in old.items()}, "转换墙段类型")

    def split_selected(self) -> None:
        old = {key: self.walls[key] for key in self.view.wall_layer.selected}
        new = {}
        for wall in old.values():
            for piece in split_wall(wall, ((wall.x1 + wall.x2) / 2, (wall.y1 + wall.y2) / 2)):
                new[piece.id] = piece
        if old:
            self.view.walls_requested.emit(old, new, "中点拆分墙段")
