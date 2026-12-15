"""Qt scene units are original pixels; only the view transform changes on zoom."""
from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QImage, QMouseEvent, QPixmap, QTransform, QWheelEvent
from PySide6.QtWidgets import QGraphicsPixmapItem, QGraphicsScene, QGraphicsView

from app.grid.grid_model import Grid
from app.image.image_loader import MapImage, preview_rgb
from app.project.project_model import Project
from app.ui.grid_overlay import GridOverlay
from app.ui.wall_interaction import WallInteraction
from app.ui.wall_layer import WallLayer


class MapWorkspace(QGraphicsView):
    coordinates_changed = Signal(float, float)
    zoom_changed = Signal(float)
    grid_changed = Signal(object)
    grid_committed = Signal(object, object)
    walls_requested = Signal(object, object, str)
    document_changed = Signal()
    selection_changed = Signal(int)
    scene_reset = Signal()
    review_clicked = Signal(object, bool)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.asset: MapImage | None = None
        self.map_item: QGraphicsPixmapItem | None = None
        self.setBackgroundBrush(Qt.GlobalColor.black)
        self.setMouseTracking(True)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.NoAnchor)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self._pan_position = None
        self.grid = Grid()
        self.grid_item = None
        self.grid_visible = True
        self.mode = "pan"
        self._grid_drag = None
        self.project: Project | None = None
        self.wall_layer = WallLayer(self.scene())
        self.editor = WallInteraction(self)

    def set_project(self, project: Project) -> None:
        self.editor.cancel()
        self.project = project
        self.grid = project.grid
        self.set_image(project.image)
        self.wall_layer.sync(project.walls)
        self.grid_changed.emit(self.grid)
        self.document_changed.emit()

    def set_image(self, asset: MapImage) -> None:
        self.asset = asset
        self.editor.cancel()
        self.wall_layer.reset()
        self.scene_reset.emit()
        self.scene().clear()
        rgb, width, height = preview_rgb(asset)
        image = QImage(rgb, width, height, width * 3, QImage.Format.Format_RGB888).copy()
        self.map_item = self.scene().addPixmap(QPixmap.fromImage(image))
        self.map_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.map_item.setTransform(QTransform.fromScale(asset.width / width, asset.height / height))
        self.map_item.setZValue(-100)
        self.grid_item = GridOverlay(QRectF(0, 0, asset.width, asset.height), self.grid)
        self.scene().addItem(self.grid_item)
        self.grid_item.setVisible(self.grid_visible)
        margin = max(asset.width, asset.height) * 0.1
        self.setSceneRect(QRectF(0, 0, asset.width, asset.height).adjusted(-margin, -margin, margin, margin))
        self.fit_map()

    def set_grid(self, grid: Grid) -> None:
        self.grid = grid
        if self.project:
            self.project.grid = grid
        if self.grid_item:
            self.grid_item.grid = grid
            self.grid_item.update()
        self.grid_changed.emit(grid)

    def apply_walls(self, before: dict, after: dict, label: str = "") -> None:
        if not self.project:
            return
        for key in before:
            self.project.walls.pop(key, None)
        self.project.walls.update(after)
        self.wall_layer.sync(self.project.walls, set(before) | set(after))
        self.document_changed.emit()

    def show_grid(self, visible: bool) -> None:
        self.grid_visible = visible
        if self.grid_item:
            self.grid_item.setVisible(visible)

    def set_mode(self, mode: str) -> None:
        self.editor.cancel()
        self.mode = mode
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag if mode == "pan" else QGraphicsView.DragMode.NoDrag)

    def in_map(self, p: QPointF) -> bool:
        return self.asset is not None and 0 <= p.x() <= self.asset.width and 0 <= p.y() <= self.asset.height

    def fit_map(self) -> None:
        if self.asset:
            self.fitInView(QRectF(0, 0, self.asset.width, self.asset.height), Qt.AspectRatioMode.KeepAspectRatio)
            self.zoom_changed.emit(self.transform().m11())

    def reset_zoom(self) -> None:
        self.resetTransform()
        self.zoom_changed.emit(1)

    def zoom(self, factor: float, anchor=None) -> None:
        current = self.transform().m11()
        target = max(0.01, min(20.0, current * factor))
        position = anchor if anchor is not None else self.viewport().rect().center()
        before = self.mapToScene(position)
        self.scale(target / current, target / current)
        after = self.mapToScene(position)
        delta = after - before
        self.translate(delta.x(), delta.y())
        self.zoom_changed.emit(target)

    def wheelEvent(self, event: QWheelEvent) -> None:
        self.zoom(1.2 ** (event.angleDelta().y() / 120), event.position().toPoint())
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.MiddleButton:
            self._pan_position = event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if self.mode == "grid" and event.button() == Qt.MouseButton.LeftButton and self.asset:
            self._grid_drag = (self.mapToScene(event.position().toPoint()), self.grid)
            event.accept()
            return
        if self.mode == "review" and event.button() == Qt.MouseButton.LeftButton and self.asset:
            point = self.mapToScene(event.position().toPoint())
            self.review_clicked.emit((point.x(), point.y()), bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier))
            event.accept()
            return
        if self.editor.press(event):
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        point = self.mapToScene(event.position().toPoint())
        self.coordinates_changed.emit(point.x(), point.y())
        if self._grid_drag is not None:
            origin, original = self._grid_drag
            self.set_grid(replace(original, offset_x=original.offset_x + round(point.x() - origin.x()),
                                  offset_y=original.offset_y + round(point.y() - origin.y())))
            event.accept()
            return
        if self._pan_position is not None:
            delta = event.position().toPoint() - self._pan_position
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            self._pan_position = event.position().toPoint()
            event.accept()
            return
        if self.editor.move(event):
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._grid_drag is not None and event.button() == Qt.MouseButton.LeftButton:
            _, old = self._grid_drag
            self._grid_drag = None
            self.grid_committed.emit(old, self.grid)
            event.accept()
            return
        if event.button() == Qt.MouseButton.MiddleButton:
            self._pan_position = None
            self.unsetCursor()
            event.accept()
            return
        if self.editor.release(event):
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Escape, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.editor.cancel()
            if self._grid_drag:
                _, old = self._grid_drag
                self._grid_drag = None
                self.set_grid(old)
            event.accept()
            return
        super().keyPressEvent(event)
