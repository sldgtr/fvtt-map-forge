from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QAction, QActionGroup, QKeySequence, QUndoStack
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
)

from app.foundry.exporter import export_scene
from app.foundry.scene_model import SceneModel
from app.grid.detector import GridEstimate, detect_grid
from app.image.image_utils import crop_geometry
from app.project.project_model import Project
from app.ui.analysis_controller import AnalysisController
from app.ui.commands import CropCommand, GridCommand, WallCommand
from app.ui.crop_dialog import CropDialog
from app.ui.export_dialog import ExportDialog
from app.ui.grid_panel import GridPanel
from app.ui.map_workspace import MapWorkspace
from app.ui.pdf_dialog import PdfDialog
from app.ui.project_actions import ProjectActions
from app.ui.workers import Jobs


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("FVTT Map Forge")
        self.resize(1360, 900)
        self.setMinimumSize(900, 620)
        self.workspace = MapWorkspace(self)
        self.undo_stack = QUndoStack(self)
        self.undo_stack.setUndoLimit(200)
        self.setCentralWidget(self.workspace)
        self.menus = {name: self.menuBar().addMenu(name) for name in ("文件", "编辑", "视图", "工具", "导出")}
        self.toolbar = self.addToolBar("地图工具")
        self.action("打开文件", self.open_image, "Ctrl+O", "文件", True)
        self.action("适应窗口", self.workspace.fit_map, "F", "视图", True)
        self.action("原始大小", self.workspace.reset_zoom, "Ctrl+0", "视图")
        self.action("放大", lambda: self.workspace.zoom(1.2), "+", "视图")
        self.action("缩小", lambda: self.workspace.zoom(1 / 1.2), "-", "视图")
        self.tool_group = QActionGroup(self)
        self.tool_actions = {}
        for label, mode, key in (("选择", "select", "V"), ("平移", "pan", "H"), ("网格", "grid", "G"),
                                 ("墙", "wall", "W"), ("门", "door", "D"), ("暗门", "secret", "S")):
            self.add_tool(label, mode, key)
        self.tool_actions["pan"].setChecked(True)
        dock = QDockWidget("地图与工具选项", self)
        self.panel = GridPanel()
        self.panel.setMinimumWidth(250)
        dock.setWidget(self.panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        self.panel.grid_requested.connect(self.change_grid)
        self.workspace.grid_committed.connect(self.commit_grid)
        self.panel.visibility_changed.connect(self.workspace.show_grid)
        self.workspace.grid_changed.connect(self.panel.set_grid)
        self.jobs = Jobs(self)
        self.files = ProjectActions(self)
        self.action("保存项目", lambda: self.files.save(), "Ctrl+S", "文件")
        self.action("项目另存为", lambda: self.files.save(True), "Ctrl+Shift+S", "文件")
        self.action("从 PDF 导入", self.choose_pdf, "Ctrl+P", "文件")
        self.action("裁剪地图", self.crop_map, menu="工具")
        self.action("Foundry 场景包…", self.export_map, "Ctrl+E", "导出", True)
        self.jobs.failed.connect(lambda message: QMessageBox.warning(self, "操作失败", message))
        self.jobs.busy_changed.connect(lambda busy: self.panel.detect.setEnabled(not busy))
        self.panel.detect_requested.connect(self.estimate_grid)
        self.workspace.walls_requested.connect(lambda before, after, label: self.undo_stack.push(WallCommand(self.workspace, before, after, label)))
        undo_action = self.action("撤销", lambda: self.history(False), "Ctrl+Z", "编辑")
        redo_action = self.action("重做", lambda: self.history(True), "Ctrl+Y", "编辑")
        redo_action.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        undo_action.setEnabled(False)
        redo_action.setEnabled(False)
        self.undo_stack.canUndoChanged.connect(undo_action.setEnabled)
        self.undo_stack.canRedoChanged.connect(redo_action.setEnabled)
        self.undo_stack.cleanChanged.connect(self.on_clean_changed)
        self.setWindowTitle("FVTT Map Forge V3[*]")
        self.action("删除选中墙段", self.workspace.editor.delete_selected, "Delete", "编辑")
        self.action("中点拆分", self.workspace.editor.split_selected, "X", "编辑")
        for label, kind in (("墙", "wall"), ("门", "door"), ("暗门", "secret")):
            self.action(f"选中段转换为{label}", lambda checked=False, k=kind: self.workspace.editor.convert_selected(k), menu="编辑")
        for label, callback in (("吸附墙端点", lambda value: setattr(self.workspace.editor, "snap_endpoints", value)),
                                 ("吸附网格交点", lambda value: setattr(self.workspace.editor, "snap_grid", value)),
                                 ("显示墙与门", self.show_walls)):
            checkbox = QCheckBox(label)
            checkbox.setChecked(True)
            checkbox.toggled.connect(callback)
            self.panel.layout().insertWidget(self.panel.layout().count() - 1, checkbox)
        self.wall_count = QLabel("墙段：0")
        self.panel.layout().insertWidget(2, self.wall_count)
        self.workspace.document_changed.connect(self.update_wall_count)
        self.workspace.selection_changed.connect(self.update_wall_count)
        self.panel.help.setText("滚轮缩放 · 中键平移 · F 适应\nW 墙 · D 门 · S 暗门 · V 选择\n连续点击绘制；右键 / Enter 结束\nEscape 取消当前预览\n拖动选中端点；Ctrl 点击多选\nX 中点拆分 · Delete 删除\n按住 Alt 临时关闭吸附")
        self.coordinates = QLabel("X: —  Y: —")
        self.zoom_label = QLabel("100%")
        self.statusBar().addPermanentWidget(self.coordinates)
        self.statusBar().addPermanentWidget(self.zoom_label)
        self.workspace.coordinates_changed.connect(lambda x, y: self.coordinates.setText(f"X: {x:.1f}  Y: {y:.1f} px"))
        self.workspace.zoom_changed.connect(lambda z: self.zoom_label.setText(f"{z:.0%}"))
        self.statusBar().showMessage("就绪 · 本地离线地图工作台")
        self.analysis = AnalysisController(self)
        self.add_tool("插门", "insert_door", "I")
        self.panel.help.setText(self.panel.help.text() + "\nI 插门：沿已有墙拖出门宽")
        from app.ui.adventure_window import AdventureWindow
        self.adventure = AdventureWindow(self)
        self.action("冒险分析", self.show_adventure, "Ctrl+Shift+A", "文件", True)

    def show_adventure(self):
        self.adventure.show()
        self.adventure.raise_()

    def action(self, text, callback, shortcut=None, menu="工具", toolbar=False) -> QAction:
        action = QAction(text, self)
        if shortcut:
            action.setShortcut(QKeySequence(shortcut))
            if len(shortcut) == 1 or shortcut == "Delete":
                action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                self.workspace.addAction(action)
        action.triggered.connect(callback)
        self.menus[menu].addAction(action)
        if toolbar:
            self.toolbar.addAction(action)
        return action

    def add_tool(self, label: str, mode: str, key: str) -> None:
        action = self.action(label, lambda: self.workspace.set_mode(mode), key, toolbar=True)
        action.setCheckable(True)
        self.tool_group.addAction(action)
        self.tool_actions[mode] = action

    def open_image(self) -> None:
        self.files.choose_open()

    def show_walls(self, visible: bool) -> None:
        self.workspace.wall_layer.set_visible(visible, self.workspace.project.walls if self.workspace.project else {})

    def history(self, redo: bool) -> None:
        self.workspace.editor.cancel()
        if redo:
            self.undo_stack.redo()
        else:
            self.undo_stack.undo()

    @Slot(bool)
    def on_clean_changed(self, clean: bool) -> None:
        self.setWindowModified(not clean or self.files.imported)

    def change_grid(self, grid) -> None:
        self.commit_grid(self.workspace.grid, grid)

    def commit_grid(self, before, after) -> None:
        if before != after and self.workspace.project:
            self.undo_stack.push(GridCommand(self.workspace, before, after))

    def update_wall_count(self, *_args) -> None:
        count = len(self.workspace.project.walls) if self.workspace.project else 0
        self.wall_count.setText(f"墙段：{count} · 已选：{len(self.workspace.wall_layer.selected)}")
        if self.workspace.project:
            project = self.workspace.project
            self.panel.map_info.setText(f"{project.name}\n{project.image.width} × {project.image.height} px · {project.image.format}")

    def estimate_grid(self) -> None:
        if not self.workspace.asset:
            return
        asset = self.workspace.asset
        self.panel.confidence.setText("正在分析重复线条…")
        def completed(estimate: GridEstimate) -> None:
            if self.workspace.asset is not asset:
                return
            self.change_grid(replace(self.workspace.grid, grid_size=estimate.grid.grid_size,
                                     offset_x=estimate.grid.offset_x, offset_y=estimate.grid.offset_y))
            self.panel.confidence.setText(f"置信度 {estimate.confidence:.0%}\n{estimate.explanation}")
        self.jobs.start(lambda: detect_grid(asset), completed)

    def open_path(self, path: Path) -> None:
        self.files.open_path(path)

    def choose_pdf(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "从 PDF 导入地图", "", "PDF (*.pdf)")
        if path:
            self.files.open_path(Path(path))

    def open_pdf(self, path: Path) -> None:
        dialog = PdfDialog(path, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_image:
            asset = dialog.result_image
            name = f"{path.stem} - p{asset.metadata.get('page', 1)}"
            self.files.install(Project(name, asset))

    def crop_map(self) -> None:
        project = self.workspace.project
        if project is None or self.jobs.pending:
            return
        self.workspace.editor.cancel()
        dialog = CropDialog(project.image, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        box = dialog.box
        if box == (0, 0, project.image.width, project.image.height):
            return
        snapshot = Project(project.name, project.image, project.grid, dict(project.walls))
        def ready(state) -> None:
            if (project is self.workspace.project and project.image is snapshot.image
                    and project.grid == snapshot.grid and project.walls == snapshot.walls):
                self.undo_stack.push(CropCommand(self.workspace, state))
                self.panel.map_info.setText(f"{project.name}\n{project.image.width} × {project.image.height} px · PNG")
            else:
                self.statusBar().showMessage("裁剪计算期间地图发生编辑，本次裁剪未应用，请重试。", 6000)
        self.jobs.start(lambda: crop_geometry(snapshot, box), ready)

    def export_map(self) -> None:
        if self.workspace.project is None or self.jobs.pending:
            return
        try:
            dialog = ExportDialog(SceneModel.from_project(self.workspace.project), self)
        except ValueError as error:
            QMessageBox.warning(self, "无法导出", str(error))
            return
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        def ready(path: Path) -> None:
            self.statusBar().showMessage(f"导出完成：{path}", 10000)
            QMessageBox.information(self, "场景包已导出", f"{path}\n\n按包内“导入说明.txt”上传 assets 并导入 scene.json。")
        scene, target = dialog.scene, dialog.target
        folder, version = dialog.asset_folder.text().strip(), dialog.version.currentData()
        optimized, quality = dialog.format.currentData(), dialog.quality.value()
        self.jobs.start(lambda: export_scene(scene, target, folder, version, optimized, quality), ready)

    def closeEvent(self, event) -> None:
        if self.jobs.pending:
            self.statusBar().showMessage("请等待地图分析或文件操作完成。", 4000)
            event.ignore()
            return
        if not self.adventure.may_close(self.close):
            event.ignore()
            return
        project = self.workspace.project
        if (project and self.adventure.bundle
                and project.metadata.get("adventure_id") == self.adventure.bundle.graph.id):
            event.accept()
            return
        if not self.files.may_replace(self.close):
            event.ignore()
            return
        event.accept()
