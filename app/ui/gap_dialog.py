from copy import deepcopy

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
)

from app.analysis.models import MapAnalysisResult
from app.analysis.walls.gaps import find_gaps, repair_gaps
from app.ui.analysis_controller import AnalysisCommand
from app.utils.geometry import distance


class GapDialog(QDialog):
    def __init__(self, controller):
        super().__init__(controller.window)
        self.controller = controller
        self.items = []
        self.setWindowTitle("查找墙缝 · 已接受墙体")
        self.resize(420, 420)
        layout = QVBoxLayout(self)
        label = QLabel("检测未连接的近邻端点和 T 形接点。选中条目可在地图上定位；修复可撤销。")
        label.setWordWrap(True)
        layout.addWidget(label)
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self.highlight)
        layout.addWidget(self.list)
        row = QHBoxLayout()
        for label, callback in (("修复选中", lambda: self.fix(False)), ("忽略选中", self.ignore), ("修复高置信度", lambda: self.fix(True))):
            button = QPushButton(label)
            button.clicked.connect(callback)
            row.addWidget(button)
        layout.addLayout(row)
        self.refresh()

    def refresh(self):
        self.clear_items()
        controller = self.controller
        ignored = (controller.state or {}).get("ignored_gaps", [])
        self.gaps = find_gaps(controller.view.project.walls.values(), max(1, controller.current_settings().snap_distance), ignored)
        self.list.clear()
        for gap in self.gaps:
            self.list.addItem(f"间隙 {distance(gap.a, gap.b):.1f} px · 置信度 {gap.confidence:.0%}")
        if not self.gaps:
            self.list.addItem("未发现符合当前距离阈值的可疑墙缝。")
        self.list.setCurrentRow(0)

    def clear_items(self):
        for item in self.items:
            self.controller.view.scene().removeItem(item)
        self.items.clear()

    def highlight(self, index):
        self.clear_items()
        if not 0 <= index < len(self.gaps):
            return
        gap = self.gaps[index]
        view = self.controller.view
        radius = 14/view.transform().m11()
        x, y = gap.a
        pen = QPen(QColor("#ff5e71"), 3)
        pen.setCosmetic(True)
        item = view.scene().addEllipse(x-radius, y-radius, radius*2, radius*2, pen)
        item.setZValue(50)
        item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
        self.items.append(item)
        view.centerOn(x, y)

    def fix(self, high):
        index = self.list.currentRow()
        chosen = [g for g in self.gaps if g.confidence >= 0.8] if high else self.gaps[index:index+1]
        c = self.controller
        before, after = repair_gaps(c.view.project.walls, chosen)
        if before:
            c.window.undo_stack.push(AnalysisCommand(c.view, c.state, c.state, before, after, "修复墙缝"))
        self.refresh()

    def ignore(self):
        index = self.list.currentRow()
        if not 0 <= index < len(self.gaps):
            return
        c = self.controller
        state = deepcopy(c.state or MapAnalysisResult([], {}).to_dict())
        state.setdefault("ignored_gaps", []).append(self.gaps[index].key)
        c.window.undo_stack.push(AnalysisCommand(c.view, c.state, state, label="忽略墙缝"))
        self.refresh()

    def done(self, result):
        self.clear_items()
        super().done(result)
