import math

from PySide6.QtCore import QLineF, QRectF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QGraphicsItem

from app.grid.grid_model import Grid


class GridOverlay(QGraphicsItem):
    def __init__(self, bounds: QRectF, grid: Grid) -> None:
        super().__init__()
        self.bounds = bounds
        self.grid = grid
        self.setZValue(1)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemUsesExtendedStyleOption)

    def boundingRect(self) -> QRectF:
        return self.bounds

    def paint(self, painter, option, widget=None) -> None:
        grid = self.grid
        visible = option.exposedRect.intersected(self.bounds)
        scale = abs(painter.worldTransform().m11()) or 1
        # At a distant zoom only draw every Nth line; stored spacing is unchanged.
        stride = max(1, math.ceil(7 / (grid.grid_size * scale))) * grid.grid_size
        pen = QPen(QColor(112, 215, 226, 120), 1)
        pen.setCosmetic(True)
        painter.setPen(pen)
        lines = []
        x = math.ceil((visible.left() - grid.offset_x) / stride) * stride + grid.offset_x
        while x <= visible.right():
            lines.append(QLineF(x, visible.top(), x, visible.bottom()))
            x += stride
        y = math.ceil((visible.top() - grid.offset_y) / stride) * stride + grid.offset_y
        while y <= visible.bottom():
            lines.append(QLineF(visible.left(), y, visible.right(), y))
            y += stride
        painter.drawLines(lines)
