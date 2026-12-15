"""Qt review orchestration. All image algorithms live in app.analysis."""
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Slot
from PySide6.QtGui import QColor, QImage, QPen, QPixmap, QTransform
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDockWidget,
    QFileDialog,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QTreeWidgetItem,
)

from app.analysis.debug import export_debug
from app.analysis.models import AnalysisSettings, MapAnalysisResult
from app.analysis.pipeline import analyze
from app.analysis.walls.cleanup import length
from app.ui.analysis_panel import AnalysisPanel
from app.ui.commands import WallCommand
from app.ui.region_dialog import RegionDialog
from app.walls.door_editor import insert_door
from app.walls.wall_editor import nearest_wall


class AnalysisCommand(WallCommand):
    def __init__(self, view, before_state, after_state, before=None, after=None, label="更新检测审核"):
        super().__init__(view, before or {}, after or {}, label)
        self.before_state, self.after_state = deepcopy(before_state), deepcopy(after_state)

    def _apply(self, state, before, after):
        if state is None:
            self.view.project.metadata.pop("analysis", None)
        else:
            self.view.project.metadata["analysis"] = deepcopy(state)
        self.view.apply_walls(before, after)

    def redo(self):
        self._apply(self.after_state, self.before, self.after)

    def undo(self):
        self._apply(self.before_state, self.after, self.before)


class AnalysisController(QObject):
    def __init__(self, window):
        super().__init__(window)
        self.window, self.view = window, window.workspace
        self.panel = AnalysisPanel()
        self.dock = QDockWidget("检测与审核", window)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.panel)
        self.dock.setWidget(scroll)
        self.dock.setMinimumWidth(310)
        window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.result = None
        self.items = {}
        self.debug_item = None
        self.worker = None
        self.generation = 0
        self.settings = AnalysisSettings()
        self.panel.advanced.set_settings(self.settings)
        self.panel.advanced.changed.connect(self.settings_changed)
        self.panel.sensitivity.valueChanged.connect(self.settings_changed)
        self.panel.preset.currentIndexChanged.connect(self.preset_changed)
        self.panel.detect.clicked.connect(lambda: self.run())
        self.panel.region.setVisible(True)
        self.panel.region.clicked.connect(self.choose_region)
        self.panel.cancel.clicked.connect(self.cancel)
        self.panel.accept_all.clicked.connect(lambda: self.accept("all"))
        self.panel.accept_high.clicked.connect(lambda: self.accept("high"))
        self.panel.accept_selected.clicked.connect(lambda: self.accept("selected"))
        self.panel.reject_all.clicked.connect(lambda: self.reject(True))
        self.panel.reject_selected.clicked.connect(lambda: self.reject(False))
        self.panel.list.itemSelectionChanged.connect(self.selection_changed)
        self.panel.view_mode.currentIndexChanged.connect(self.comparison)
        self.panel.debug_export.clicked.connect(self.export_debug)
        self.view.scene_reset.connect(self.reset_items)
        self.view.document_changed.connect(self.reload)
        self.view.grid_changed.connect(self.grid_changed)
        self.view.review_clicked.connect(self.select_at)
        window.action("检测墙体", lambda: self.run(), menu="工具", toolbar=True)
        window.action("审核检测结果", self.review_mode, menu="工具")
        window.action("查找墙缝", self.find_gaps, menu="工具")
        self.gap_button = QPushButton("查找已接受墙体的间隙…")
        self.gap_button.clicked.connect(self.find_gaps)
        self.panel.extra.addWidget(self.gap_button)
        self.door_button = QPushButton("检测门（实验）")
        self.door_button.clicked.connect(lambda: self.run(doors_only=True))
        self.panel.extra.addWidget(self.door_button)
        row = QHBoxLayout()
        self.accept_kind = QComboBox()
        for text, kind in (("门", "door"), ("暗门", "secret"), ("普通墙", "wall")):
            self.accept_kind.addItem(text, kind)
        button = QPushButton("选中按此类型接受")
        button.clicked.connect(lambda: self.accept("selected", self.accept_kind.currentData()))
        row.addWidget(self.accept_kind)
        row.addWidget(button)
        self.panel.extra.addLayout(row)

    def find_gaps(self):
        if self.view.project is None:
            return
        from app.ui.gap_dialog import GapDialog
        GapDialog(self).exec()

    @property
    def state(self):
        return self.view.project.metadata.get("analysis") if self.view.project else None

    def selected_ids(self):
        return {item.data(0, Qt.ItemDataRole.UserRole) for item in self.panel.list.selectedItems()}

    def review_mode(self):
        self.dock.show()
        self.view.set_mode("review")
        for action in self.window.tool_actions.values():
            action.setChecked(False)

    def reset_items(self):
        self.items.clear()
        self.debug_item = None
        self.result = None

    def grid_changed(self, _grid):
        if self.worker:
            self.cancel()

    def current_settings(self):
        return replace(self.panel.advanced.read(self.settings), sensitivity=self.panel.sensitivity.value()/100)

    def preset_changed(self):
        self.settings = AnalysisSettings.for_preset(self.panel.preset.currentData())
        self.panel.advanced.set_settings(self.settings)
        self.panel.sensitivity.blockSignals(True)
        self.panel.sensitivity.setValue(round(self.settings.sensitivity*100))
        self.panel.sensitivity.blockSignals(False)
        self.settings_changed()

    def settings_changed(self):
        if not self.view.project:
            return
        if self.worker:
            self.cancel()
        from app.analysis.models import settings_dict
        settings = self.current_settings()
        state = deepcopy(self.state or MapAnalysisResult([], {}).to_dict())
        state["settings"] = settings_dict(settings)
        if state != self.state:
            self.window.undo_stack.push(AnalysisCommand(self.view, self.state, state, label="调整检测参数"))

    def choose_region(self):
        if self.view.asset is None or self.window.jobs.pending:
            return
        dialog = RegionDialog(self.view.asset, self.window)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.run(dialog.box)

    def run(self, region=None, doors_only=False):
        if self.view.project is None or self.window.jobs.pending:
            return
        self.review_mode()
        project, asset, grid = self.view.project, self.view.asset, self.view.grid
        settings = self.current_settings()
        self.generation += 1
        generation = self.generation
        self.panel.detect.setEnabled(False)
        self.panel.cancel.setEnabled(True)
        self.panel.cancel.setVisible(True)
        self.panel.progress.setVisible(True)
        self.panel.summary.setText("正在分析；完成前可取消。")

        def ready(result):
            if generation != self.generation or self.view.project is not project or self.view.asset is not asset or self.view.grid != grid:
                return
            self.result = result
            result_state = result.to_dict()
            result_state["settings"] = result.metadata["settings"]
            if doors_only:
                result.candidates = [c for c in result.candidates if c.wall.type != "wall"]
                result.candidates = [c for c in self.candidates.values() if c.wall.type == "wall"] + result.candidates
            if region and self.state:
                x1, y1, x2, y2 = region
                keep = [c for c in self.candidates.values() if not all(x1 <= x <= x2 and y1 <= y <= y2 for x, y in (c.wall.a, c.wall.b))]
                result.candidates = keep + result.candidates
            result_state["candidates"] = [c.to_dict() for c in result.candidates]
            self.window.undo_stack.push(AnalysisCommand(self.view, self.state, result_state, label="生成待审核检测结果"))
        self.worker = self.window.jobs.start_analysis(
            lambda cancel, progress: analyze(asset, settings, grid, region, cancel, progress),
            ready, self.progress)
        self.worker.signals.finished.connect(self.finished)

    @Slot(str, int)
    def progress(self, label, percent):
        self.panel.progress.setValue(percent)
        self.panel.summary.setText(label)

    @Slot()
    def finished(self):
        self.worker = None
        self.panel.detect.setEnabled(True)
        self.panel.cancel.setEnabled(False)
        self.panel.cancel.setVisible(False)
        self.panel.progress.setVisible(False)
        self.reload()

    def cancel(self):
        self.generation += 1
        if self.worker:
            self.worker.cancel.set()
        self.panel.summary.setText("已请求取消，现有审核结果保留。")

    def reload(self):
        selected = self.selected_ids()
        self.panel.list.blockSignals(True)
        self.panel.list.clear()
        for item in self.items.values():
            self.view.scene().removeItem(item)
        self.items.clear()
        state = self.state
        if state:
            saved = state.get("settings", state.get("metadata", {}).get("settings"))
            if saved:
                try:
                    self.settings = AnalysisSettings.from_dict(saved)
                    self.panel.advanced.set_settings(self.settings)
                    self.panel.sensitivity.blockSignals(True)
                    self.panel.sensitivity.setValue(round(self.settings.sensitivity*100))
                    self.panel.sensitivity.blockSignals(False)
                    self.panel.preset.blockSignals(True)
                    self.panel.preset.setCurrentIndex(self.panel.preset.findData(self.settings.preset))
                    self.panel.preset.blockSignals(False)
                except (TypeError, ValueError):
                    pass
        candidates = []
        if state:
            try:
                candidates = MapAnalysisResult.from_dict(state).candidates
            except (KeyError, TypeError, ValueError):
                self.panel.summary.setText("项目中的检测结果无法读取；可以重新检测。")
        self.candidates = {c.wall.id: c for c in candidates}
        for index, candidate in enumerate(candidates, 1):
            w = candidate.wall
            name = {"wall": "墙", "door": "门?", "secret": "暗门?"}[w.type]
            row = QTreeWidgetItem([f"{name} {index}", f"{candidate.confidence:.0%}", f"{length(w):.0f}"])
            row.setData(0, Qt.ItemDataRole.UserRole, w.id)
            self.panel.list.addTopLevelItem(row)
            row.setSelected(w.id in selected)
            item = self.view.scene().addLine(*w.coordinates)
            item.setZValue(25)
            item.setAcceptedMouseButtons(Qt.MouseButton.NoButton)
            item.setToolTip(f"{name} · {candidate.confidence:.0%} · {length(w):.0f} px")
            self.items[w.id] = item
        self.panel.list.blockSignals(False)
        if state:
            d = state.get("diagnostics", {})
            self.panel.summary.setText(f"待审核 {len(candidates)} 段 · 绿色高 / 黄色中 / 灰色低\n"
                                       f"网络估计：{d.get('closed_regions', 0)} 封闭区 · {d.get('open_boundaries', 0)} 开口端点")
            if d.get("proposal_limit_reached"):
                self.panel.summary.setText(self.panel.summary.text()+"\n结构数量达到上限，请缩小检测区域。")
        else:
            self.panel.summary.setText("载入地图后开始检测。结果先留在这里审核。")
        self.selection_changed()
        self.comparison()

    def selection_changed(self):
        selected = self.selected_ids()
        for key, item in self.items.items():
            candidate = self.candidates[key]
            color = "#48e0b0" if candidate.confidence >= 0.8 else "#e3c878" if candidate.confidence >= 0.55 else "#a3adb7"
            if candidate.wall.type != "wall":
                color = "#ff9d45"
            pen = QPen(QColor("#e5faff" if key in selected else color), 4 if key in selected else 2.5)
            pen.setCosmetic(True)
            if candidate.confidence < 0.55 or candidate.wall.type != "wall":
                pen.setStyle(Qt.PenStyle.DashLine)
            item.setPen(pen)
        if len(selected) == 1:
            c = self.candidates[next(iter(selected))]
            e = c.evidence
            self.panel.details.setText(f"置信度 {c.confidence:.0%} · 长度 {length(c.wall):.0f} px\n"
                                       f"厚度约 {e.get('thickness', 0):.1f} px · 邻接 {e.get('connectivity', 0)}\n"
                                       f"双边证据 {'强' if e.get('parallel_edges') else '弱'} · 网格契合 {'有' if e.get('grid_alignment') else '无'}")
        else:
            self.panel.details.setText(f"已选 {len(selected)} 段；点击地图候选或列表多选。")

    def select_at(self, point, multiple):
        hit = nearest_wall(point, (c.wall for c in self.candidates.values()), 10/self.view.transform().m11())
        self.panel.list.blockSignals(True)
        for i in range(self.panel.list.topLevelItemCount()):
            row = self.panel.list.topLevelItem(i)
            matched = hit is not None and row.data(0, Qt.ItemDataRole.UserRole) == hit.id
            row.setSelected(not row.isSelected() if matched and multiple else matched or (multiple and row.isSelected()))
        self.panel.list.blockSignals(False)
        self.selection_changed()

    def accept(self, which, kind=None):
        if not self.state:
            return
        if self.worker:
            self.cancel()
        selected = self.selected_ids()
        chosen = [c for c in self.candidates.values() if which == "all" or
                  (which == "high" and c.confidence >= 0.8) or (which == "selected" and c.wall.id in selected)]
        if not chosen:
            return
        after = {}
        before = {}
        existing = {(*sorted((w.a, w.b)), w.type) for w in self.view.project.walls.values()}
        for c in chosen:
            wall = replace(c.wall, type=kind or c.wall.type, properties={**c.wall.properties,
                           "source": "auto_detection", "confidence": c.confidence, "detection": c.evidence})
            if (*sorted((wall.a, wall.b)), wall.type) not in existing:
                after[wall.id] = wall
        # Insert doors last, cutting both already accepted and same-batch walls.
        combined = dict(self.view.project.walls)
        combined.update(after)
        for door in list(combined.values()):
            if door.type not in ("door", "secret"):
                continue
            removed, pieces = insert_door(combined, door)
            for key in removed:
                combined.pop(key, None)
            combined.update(pieces)
        before = {k:w for k,w in self.view.project.walls.items() if combined.get(k) != w}
        after = {k:w for k,w in combined.items() if self.view.project.walls.get(k) != w}
        chosen_ids = {c.wall.id for c in chosen}
        state = deepcopy(self.state)
        state["candidates"] = [c.to_dict() for c in self.candidates.values() if c.wall.id not in chosen_ids]
        self.window.undo_stack.push(AnalysisCommand(self.view, self.state, state, before=before, after=after, label=f"接受 {len(chosen)} 个检测候选"))

    def reject(self, all_candidates):
        if not self.state:
            return
        if self.worker:
            self.cancel()
        selected = self.selected_ids()
        state = deepcopy(self.state)
        state["candidates"] = [] if all_candidates else [c.to_dict() for c in self.candidates.values() if c.wall.id not in selected]
        if state != self.state:
            self.window.undo_stack.push(AnalysisCommand(self.view, self.state, state, label="拒绝检测候选"))

    def comparison(self):
        mode = self.panel.view_mode.currentData()
        if self.view.map_item:
            self.view.map_item.setVisible(mode != "walls")
        visible = mode != "map"
        self.view.wall_layer.set_visible(visible, self.view.project.walls if self.view.project else {})
        for item in self.items.values():
            item.setVisible(visible)
        if self.view.grid_item:
            self.view.grid_item.setVisible(self.view.grid_visible and mode == "both")
        if self.debug_item:
            self.view.scene().removeItem(self.debug_item)
            self.debug_item = None
        if mode == "debug" and self.result and self.result.debug:
            pixels = self.result.debug["morphology"]
            qimage = QImage(pixels.data, pixels.shape[1], pixels.shape[0], pixels.strides[0], QImage.Format.Format_Grayscale8).copy()
            self.debug_item = self.view.scene().addPixmap(QPixmap.fromImage(qimage))
            box = self.result.metadata["region"]
            self.debug_item.setTransform(QTransform.fromScale((box[2]-box[0])/pixels.shape[1], (box[3]-box[1])/pixels.shape[0]))
            self.debug_item.setPos(box[0], box[1])
            self.debug_item.setZValue(-50)
        elif mode == "debug" and self.state:
            self.window.statusBar().showMessage("调试图仅保存在本次会话；重新检测可恢复预览，导出诊断会按保存参数重新生成。",6000)

    def export_debug(self):
        if not self.state or self.window.jobs.pending:
            return
        directory = QFileDialog.getExistingDirectory(self.window, "选择检测诊断保存目录")
        if directory:
            result = MapAnalysisResult.from_dict(self.state)
            result.debug = self.result.debug if self.result else {}
            asset = self.view.asset
            def write_debug():
                if not result.debug and result.metadata.get("settings"):
                    from app.grid.grid_model import Grid
                    grid = Grid.from_dict(result.metadata["grid"]) if result.metadata.get("grid") else None
                    regenerated = analyze(asset, AnalysisSettings.from_dict(result.metadata["settings"]), grid, result.metadata.get("region"))
                    result.debug = regenerated.debug
                export_debug(result, Path(directory))
            self.window.jobs.start(write_debug,
                                   lambda _: self.window.statusBar().showMessage(f"诊断已导出：{directory}", 5000))
