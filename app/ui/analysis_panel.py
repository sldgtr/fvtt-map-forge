"""Compact review controls; computer-vision details stay out of the normal flow."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSlider,
    QToolButton,
    QTreeWidget,
    QVBoxLayout,
    QWidget,
)

from app.ui.analysis_settings import AnalysisSettingsWidget


class AnalysisPanel(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        title = QLabel("自动墙体 · 审核后加入地图")
        title.setStyleSheet("font-size: 15px; font-weight: 600")
        layout.addWidget(title)
        self.preset = QComboBox()
        self.preset.addItem("地城", "dungeon")
        self.preset.addItem("洞穴（实验）", "cave")
        self.preset.addItem("清晰数字地图", "digital")
        self.preset.addItem("扫描 / 印刷地图", "scanned")
        layout.addWidget(self.preset)
        self.advanced_toggle = QToolButton()
        self.advanced_toggle.setText("高级检测参数 ▸")
        self.advanced_toggle.setCheckable(True)
        layout.addWidget(self.advanced_toggle)
        self.advanced = AnalysisSettingsWidget()
        self.advanced.setVisible(False)
        layout.addWidget(self.advanced)
        self.advanced_toggle.toggled.connect(self.advanced.setVisible)
        self.detect = QPushButton("检测墙体 / 重新检测")
        layout.addWidget(self.detect)
        self.region = QPushButton("框选区域检测")
        self.region.setVisible(False)
        layout.addWidget(self.region)
        layout.addWidget(QLabel("检测灵敏度"))
        self.sensitivity = QSlider(Qt.Orientation.Horizontal)
        self.sensitivity.setRange(0, 100)
        self.sensitivity.setValue(50)
        layout.addWidget(self.sensitivity)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)
        self.cancel = QPushButton("取消分析")
        self.cancel.setEnabled(False)
        self.cancel.setVisible(False)
        layout.addWidget(self.cancel)
        self.summary = QLabel("载入地图后开始检测。结果先留在这里审核。")
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.view_mode = QComboBox()
        for label, key in (("地图 + 墙体", "both"), ("仅地图", "map"), ("仅墙体", "walls"), ("检测调试图", "debug")):
            self.view_mode.addItem(label, key)
        layout.addWidget(self.view_mode)
        self.list = QTreeWidget()
        self.list.setHeaderLabels(["候选", "置信度", "长度 px"])
        self.list.setColumnWidth(0, 82)
        self.list.setColumnWidth(1, 70)
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setMinimumHeight(130)
        self.list.setMaximumHeight(180)
        layout.addWidget(self.list)
        self.details = QLabel("点击候选查看信息；Ctrl / Shift 多选。")
        self.details.setWordWrap(True)
        layout.addWidget(self.details)
        self.accept_selected = QPushButton("接受选中")
        self.reject_selected = QPushButton("拒绝选中")
        self.accept_high = QPushButton("接受高置信度 ≥80%")
        self.accept_all = QPushButton("接受全部")
        self.reject_all = QPushButton("拒绝全部")
        row = QHBoxLayout()
        row.addWidget(self.accept_selected)
        row.addWidget(self.reject_selected)
        layout.addLayout(row)
        layout.addWidget(self.accept_high)
        row = QHBoxLayout()
        row.addWidget(self.accept_all)
        row.addWidget(self.reject_all)
        layout.addLayout(row)
        self.debug_export = QPushButton("导出检测诊断…")
        layout.addWidget(self.debug_export)
        self.extra = QVBoxLayout()
        layout.addLayout(self.extra)
        layout.addStretch()
