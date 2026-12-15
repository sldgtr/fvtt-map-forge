from PySide6.QtCore import QLineF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsItem

from app.walls.wall_model import Wall

COLORS = {"wall": "#ff646a", "door": "#ffbd45", "secret": "#c38aff"}


class WallLayer:
    def __init__(self, scene) -> None:
        self.scene = scene
        self.items = {}
        self.handles = []
        self.visible = True
        self.selected: set[str] = set()

    def reset(self) -> None:
        # Called before QGraphicsScene.clear, which owns all C++ items.
        self.items.clear()
        self.handles.clear()
        self.selected.clear()

    def sync(self, walls: dict[str, Wall], changed: set[str] | None = None) -> None:
        for key in changed if changed is not None else set(self.items) | set(walls):
            wall = walls.get(key)
            item = self.items.get(key)
            if wall is None:
                if item is not None:
                    self.scene.removeItem(item)
                    del self.items[key]
                self.selected.discard(key)
                continue
            if item is None:
                item = self.scene.addLine(QLineF())
                item.setZValue(10)
                item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.items[key] = item
            item.setLine(*wall.coordinates)
            color = "#7ce7f1" if key in self.selected else COLORS[wall.type]
            pen = QPen(QColor(color), 3 if key in self.selected else 2)
            pen.setCosmetic(True)
            if wall.type == "secret":
                pen.setStyle(Qt.PenStyle.DashLine)
            item.setPen(pen)
            item.setVisible(self.visible)
        self._handles(walls)

    def _handles(self, walls: dict[str, Wall]) -> None:
        for item in self.handles:
            self.scene.removeItem(item)
        self.handles.clear()
        if not self.visible:
            return
        for key in self.selected:
            if key not in walls:
                continue
            for point in (walls[key].a, walls[key].b):
                item = QGraphicsEllipseItem(-4, -4, 8, 8)
                item.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIgnoresTransformations)
                item.setBrush(QColor("#e9fbff"))
                item.setPen(QPen(QColor("#145d69")))
                item.setPos(*point)
                item.setZValue(20)
                item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
                self.scene.addItem(item)
                self.handles.append(item)

    def select(self, ids: set[str], walls: dict[str, Wall]) -> None:
        changed = self.selected | ids
        self.selected = ids
        self.sync(walls, changed)

    def set_visible(self, visible: bool, walls: dict[str, Wall]) -> None:
        self.visible = visible
        self.sync(walls)
