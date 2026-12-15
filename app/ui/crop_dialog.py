import math

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from app.ui.map_workspace import MapWorkspace


class CropView(MapWorkspace):
    crop_changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.origin = None
        self.crop_box = None
        self.rectangle = None
        self.set_mode("crop")
        self.show_grid(False)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.asset:
            point = self.mapToScene(event.position().toPoint())
            if self.in_map(point):
                self.origin = point
                if self.rectangle is None:
                    pen = QPen(QColor("#72e4ef"), 2, Qt.PenStyle.DashLine)
                    pen.setCosmetic(True)
                    self.rectangle = self.scene().addRect(QRectF(), pen, QColor(80, 180, 200, 35))
                    self.rectangle.setZValue(40)
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self.origin is not None:
            point = self.mapToScene(event.position().toPoint())
            self.rectangle.setRect(QRectF(self.origin, point).normalized().intersected(QRectF(0, 0, self.asset.width, self.asset.height)))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self.origin is not None and event.button() == Qt.MouseButton.LeftButton:
            rect = self.rectangle.rect()
            self.origin = None
            if rect.width() >= 1 and rect.height() >= 1:
                self.crop_box = (math.floor(rect.left()), math.floor(rect.top()), math.ceil(rect.right()), math.ceil(rect.bottom()))
                self.crop_changed.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)


class CropDialog(QDialog):
    def __init__(self, asset, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("裁剪地图 · 拖出保留区域")
        self.resize(1120, 780)
        layout = QVBoxLayout(self)
        self.description = QLabel("左键拖出保留区域；滚轮缩放，中键平移。不框选则使用整张图。\n已有墙段会按边界裁切，坐标与网格同时平移；工作台裁剪可撤销。")
        self.description.setWordWrap(True)
        layout.addWidget(self.description)
        self.view = CropView()
        layout.addWidget(self.view)
        self.view.set_image(asset)
        self.view.crop_changed.connect(self.update_description)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("使用此区域")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @property
    def box(self) -> tuple[int, int, int, int]:
        return self.view.crop_box or (0, 0, self.view.asset.width, self.view.asset.height)

    def update_description(self) -> None:
        x1, y1, x2, y2 = self.box
        self.description.setText(f"保留区域：X {x1} / Y {y1} / 宽 {x2-x1} / 高 {y2-y1} px\n墙段、网格随地图同步平移；工作台裁剪可撤销。")

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.view.fit_map()
