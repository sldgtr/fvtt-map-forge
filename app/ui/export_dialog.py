import uuid
from dataclasses import replace
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from app.foundry.adapters import coordinate_rounding_error
from app.foundry.alignment import alignment_for
from app.foundry.exporter import validate_asset_folder


class ExportDialog(QDialog):
    def __init__(self, scene, parent=None) -> None:
        super().__init__(parent)
        self.scene = scene
        self.setWindowTitle("导出 Foundry 场景")
        self.resize(670, 530)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name = QLineEdit(scene.name)
        self.version = QComboBox()
        self.version.addItem("Foundry VTT 14 · 原生 Level 结构", 14)
        self.version.addItem("Foundry VTT 13", 13)
        self.format = QComboBox()
        self.format.addItem("优化 WebP（默认质量 94）", True)
        self.format.addItem("原图 / 无损 PNG（需要对齐时另存原图）", False)
        self.quality = QSpinBox()
        self.quality.setRange(70, 100)
        self.quality.setValue(94)
        self.format.currentIndexChanged.connect(lambda: self.quality.setEnabled(self.format.currentData()))
        self.folder = QLineEdit(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation))
        browse = QPushButton("选择…")
        browse.clicked.connect(self.browse)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.folder)
        folder_row.addWidget(browse)
        self.package_name = f"map-forge-{datetime.now():%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:4]}"
        self.asset_folder = QLineEdit(f"uploads/map-forge/{self.package_name}")
        form.addRow("场景名称", self.name)
        form.addRow("Foundry 版本", self.version)
        form.addRow("图像模式", self.format)
        form.addRow("WebP 质量", self.quality)
        form.addRow("导出到此目录下", folder_row)
        form.addRow("Foundry 资源相对目录", self.asset_folder)
        layout.addLayout(form)
        plan = alignment_for(scene)
        self.plan = plan
        summary = QLabel(f"原图 {scene.image.width} × {scene.image.height} px → 导出 {plan.width} × {plan.height} px\n"
                         f"图像倍率 {plan.scale}× · 左补边 {plan.left} px · 上补边 {plan.top} px\n"
                         f"导出网格 {plan.grid_size} px；右 / 下边补齐整格，所有墙坐标使用相同变换。\n\n"
                         f"墙坐标最大取整误差：{coordinate_rounding_error(scene, plan):g} 导出像素（Foundry 要求整数）。\n\n"
                         "选择原图模式时，需要对齐的地图会输出无损 PNG 并附带原图。\n"
                         "图像倍率大于 1 是为了让小网格达到 Foundry 的最小尺寸。\n\n"
                         "导出后将 assets 内容放入上面的 Foundry 资源目录，再对新建场景执行“导入数据”。\n"
                         "已核对官方结构；你安装的 Foundry 中的最终显示仍需导入检查。")
        summary.setWordWrap(True)
        layout.addWidget(summary)
        layout.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("导出场景包")
        buttons.accepted.connect(self.validate_and_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def browse(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "选择导出父目录", self.folder.text())
        if path:
            self.folder.setText(path)

    @property
    def target(self) -> Path:
        return Path(self.folder.text()) / self.package_name

    def validate_and_accept(self) -> None:
        try:
            validate_asset_folder(self.asset_folder.text().strip())
            if not self.name.text().strip():
                raise ValueError("场景名称不能为空。")
            if not Path(self.folder.text()).is_dir():
                raise ValueError("请选择一个存在的导出父目录。")
        except ValueError as error:
            QMessageBox.warning(self, "检查导出选项", str(error))
            return
        self.scene = replace(self.scene, name=self.name.text().strip())
        self.accept()
