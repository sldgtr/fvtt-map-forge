from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QSpinBox,
    QWidget,
)


class AnalysisSettingsWidget(QWidget):
    changed = Signal()

    def __init__(self):
        super().__init__()
        layout = QFormLayout(self)
        self.controls = {}
        fields = [("最短墙段 px", "min_length", 1, 2000), ("端点连接距离 px", "snap_distance", 0, 100),
                  ("网格影响 0–1", "grid_influence", 0, 1), ("合并角度 °", "merge_angle", 0, 15),
                  ("轮廓简化 px", "simplify", 0.5, 100), ("门检测灵敏度", "door_sensitivity", 0, 1)]
        for label, name, low, high in fields:
            control = QDoubleSpinBox()
            control.setRange(low, high)
            control.setSingleStep(0.1 if high == 1 else 1)
            control.setDecimals(2 if high == 1 else 1)
            control.valueChanged.connect(self.changed)
            layout.addRow(label, control)
            self.controls[name] = control
        for label, name, low, high in (("分析最长边 px", "max_dimension", 256, 6000),
                                      ("边缘低阈值", "edge_low", 0, 254), ("边缘高阈值", "edge_high", 1, 255)):
            control = QSpinBox()
            control.setRange(low, high)
            control.valueChanged.connect(self.changed)
            layout.addRow(label, control)
            self.controls[name] = control
        for label, name in (("局部对比增强", "contrast"), ("适应扫描亮度", "adaptive"), ("同时提议门", "detect_doors")):
            control = QCheckBox()
            control.toggled.connect(self.changed)
            layout.addRow(label, control)
            self.controls[name] = control
        for label, name in (("平滑范围", "blur"), ("线条闭合范围", "morphology")):
            control = QComboBox()
            for value in (1, 3, 5, 7):
                control.addItem(str(value), value)
            control.currentIndexChanged.connect(self.changed)
            layout.addRow(label, control)
            self.controls[name] = control

    def set_settings(self, settings):
        for name, control in self.controls.items():
            control.blockSignals(True)
            value = getattr(settings, name)
            if isinstance(control, QCheckBox):
                control.setChecked(value)
            elif isinstance(control, QComboBox):
                control.setCurrentIndex(control.findData(value))
            else:
                control.setValue(value)
            control.blockSignals(False)

    def read(self, base):
        values = {}
        for name, control in self.controls.items():
            values[name] = control.isChecked() if isinstance(control, QCheckBox) else control.currentData() if isinstance(control, QComboBox) else control.value()
        values["edge_high"] = max(values["edge_low"]+1, values["edge_high"])
        return replace(base, **values)
