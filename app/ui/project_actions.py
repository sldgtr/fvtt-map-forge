"""File workflows, dirty-document protection and background IO."""
from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QFileDialog, QMessageBox

from app.image.image_loader import load_image
from app.project.project_io import load_project, save_project
from app.project.project_model import Project


class ProjectActions(QObject):
    def __init__(self, window) -> None:
        super().__init__(window)
        self.window = window
        self.path: Path | None = None
        self.imported = False

    @property
    def dirty(self) -> bool:
        return self.window.workspace.project is not None and (self.imported or not self.window.undo_stack.isClean())

    def may_replace(self, continuation=None) -> bool:
        if hasattr(self.window, "adventure") and self.window.adventure.jobs.pending:
            self.window.statusBar().showMessage("请等待冒险分析/保存结束。", 4000)
            return False
        if self.window.jobs.pending:
            self.window.statusBar().showMessage("请等待当前文件或分析操作完成。", 4000)
            return False
        if not self.dirty:
            return True
        answer = QMessageBox.question(self.window, "保存当前项目？", "当前地图有尚未保存的内容。",
                                      QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                                      QMessageBox.StandardButton.Save)
        if answer == QMessageBox.StandardButton.Save:
            self.save(on_success=continuation)
            return False
        return answer == QMessageBox.StandardButton.Discard

    def choose_open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self.window, "打开地图或项目", "",
                                              "地图 / PDF / 项目 (*.png *.jpg *.jpeg *.webp *.pdf *.fvttmap)")
        if path:
            self.open_path(Path(path))

    def open_path(self, path: Path, checked: bool = False) -> None:
        if not checked and not self.may_replace(lambda: self.open_path(path, True)):
            return
        if path.suffix.lower() == ".pdf":
            self.window.open_pdf(path)
            return
        self.window.workspace.editor.cancel()
        self.window.statusBar().showMessage(f"正在打开 {path.name}…")
        def read():
            if path.suffix.lower() == ".fvttmap":
                from app.document.storage import load_adventure, project_version
                return load_adventure(path) if project_version(path) == 3 else load_project(path)
            return Project(path.stem, load_image(path))
        def ready(result):
            if isinstance(result, Project):
                self.install(result, path if path.suffix.lower() == ".fvttmap" else None)
            else:
                adventure = self.window.adventure
                if adventure.bundle and adventure.dirty:
                    # Keep the completed load detached until existing adventure edits are resolved.
                    if not adventure.may_close(lambda: ready(result)):
                        return
                adventure.install(result, path)
                self.window.show_adventure()
        self.window.jobs.start(read, lambda result: QTimer.singleShot(0, lambda: ready(result)))

    def install(self, project: Project, path: Path | None = None) -> None:
        self.window.undo_stack.clear()
        self.window.workspace.set_project(project)
        self.path = path
        self.imported = path is None
        self.window.setWindowTitle(f"{project.name} — FVTT Map Forge V3[*]")
        if project.metadata.get("analysis", {}).get("candidates"):
            self.window.analysis.review_mode()
        self.window.setWindowModified(self.imported)
        self.window.panel.map_info.setText(f"{project.name}\n{project.image.width} × {project.image.height} px · {project.image.format}")
        self.window.panel.confidence.setText("尚未估算；所有参数均可手动调整。")
        self.window.statusBar().showMessage("已载入 · 中键平移，滚轮缩放；所有编辑坐标均为原图像素。")

    def save(self, save_as: bool = False, on_success=None) -> None:
        project = self.window.workspace.project
        adventure = getattr(self.window, "adventure", None)
        if project is None and adventure and adventure.bundle:
            adventure.save(on_success=on_success)
            return
        if project and adventure and adventure.bundle and project.metadata.get("adventure_id") == adventure.bundle.graph.id:
            if save_as:
                adventure.path = None
            adventure.save(on_success=on_success)
            return
        if project is None or self.window.jobs.pending:
            return
        target = self.path
        if save_as or target is None:
            name, _ = QFileDialog.getSaveFileName(self.window, "保存地图项目", str(target or f"{project.name}.fvttmap"), "地图项目 (*.fvttmap)")
            if not name:
                return
            target = Path(name)
            if target.suffix.lower() != ".fvttmap":
                target = target.with_suffix(".fvttmap")
        snapshot = Project(project.name, project.image, project.grid, dict(project.walls), deepcopy(project.metadata))
        def completed(_result) -> None:
            self.path = target
            self.imported = False
            unchanged = (project is self.window.workspace.project and project.image is snapshot.image
                         and project.grid == snapshot.grid and project.walls == snapshot.walls
                         and project.metadata == snapshot.metadata)
            if unchanged:
                self.window.undo_stack.setClean()
                self.window.setWindowModified(False)
            self.window.statusBar().showMessage(f"项目已保存：{target}", 6000)
            if on_success and unchanged:
                QTimer.singleShot(0, on_success)
            elif on_success:
                self.window.statusBar().showMessage("保存期间产生了新编辑，已保留当前地图；请再次保存后切换文件。", 8000)
        self.window.jobs.start(lambda: save_project(snapshot, target), completed)
