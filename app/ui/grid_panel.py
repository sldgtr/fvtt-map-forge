from dataclasses import replace

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.grid.grid_model import Grid


class GridPanel(QWidget):
    grid_requested = Signal(object)
    visibility_changed = Signal(bool)
    detect_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.grid = Grid()
        layout = QVBoxLayout(self)
        self.map_info = QLabel("尚未导入地图\n打开图像或从 PDF 提取地图")
        self.map_info.setWordWrap(True)
        layout.addWidget(self.map_info)
        group = QGroupBox("方格网格")
        form = QFormLayout(group)
        self.size = QSpinBox()
        self.size.setRange(10, 4096)
        self.size.setSuffix(" px")
        self.x = QSpinBox()
        self.y = QSpinBox()
        for spin in (self.x, self.y):
            spin.setRange(-1_000_000, 1_000_000)
            spin.setSuffix(" px")
        self.distance = QDoubleSpinBox()
        self.distance.setRange(0.01, 1_000_000)
        self.units = QLineEdit("ft")
        self.units.setMaxLength(32)
        for label, control in (("每格像素", self.size), ("X 偏移", self.x), ("Y 偏移", self.y),
                               ("每格距离", self.distance), ("距离单位", self.units)):
            form.addRow(label, control)
        self.visible = QCheckBox("显示网格")
        self.visible.setChecked(True)
        form.addRow(self.visible)
        self.detect = QPushButton("自动估算网格")
        form.addRow(self.detect)
        self.confidence = QLabel("尚未估算；所有参数均可手动调整。")
        self.confidence.setWordWrap(True)
        form.addRow(self.confidence)
        layout.addWidget(group)
        self.help = QLabel("滚轮：缩放\n中键拖动：平移\nF：适应窗口\n网格工具：拖动网格偏移")
        self.help.setWordWrap(True)
        layout.addWidget(self.help)
        layout.addStretch()
        self.set_grid(self.grid)
        for spin in (self.size, self.x, self.y, self.distance):
            spin.valueChanged.connect(self._request)
        self.units.editingFinished.connect(self._request)
        self.visible.toggled.connect(self.visibility_changed)
        self.detect.clicked.connect(self.detect_requested)

    def _request(self) -> None:
        grid = replace(self.grid, grid_size=self.size.value(), offset_x=self.x.value(),
                       offset_y=self.y.value(), distance=self.distance.value(), units=self.units.text().strip() or "ft")
        self.grid_requested.emit(grid)

    def set_grid(self, grid: Grid) -> None:
        self.grid = grid
        # Keep blockers alive until every widget has received the model values.
        _blockers = [QSignalBlocker(s) for s in (self.size, self.x, self.y, self.distance, self.units)]
        self.size.setValue(grid.grid_size)
        self.x.setValue(grid.offset_x)
        self.y.setValue(grid.offset_y)
        self.distance.setValue(grid.distance)
        self.units.setText(grid.units)
