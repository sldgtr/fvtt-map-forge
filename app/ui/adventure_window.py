"""Adventure review UI. All parsing and graph algorithms live in document/."""
import json
import zlib
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPixmap, QUndoCommand, QUndoStack
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTabWidget,
    QTextBrowser,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.document.assets import (
    CATEGORIES,
    add_crop,
    remove_flat_background,
    render_region,
)
from app.document.classifier import classify_assets
from app.document.markers import add_ocr_markers, link_markers, tesseract_labels
from app.document.models import Adventure, Marker, SceneReference, Source, new_id
from app.document.pipeline import analyze_adventure
from app.document.relationships import (
    link_maps,
    link_portraits,
    manual_relationship,
    merge_entities,
    review_queue,
)
from app.image.image_loader import from_bytes
from app.project.project_model import Project
from app.ui.adventure_corrections import correct_structure
from app.ui.crop_dialog import CropDialog
from app.ui.workers import Jobs

CATEGORY_NAMES = dict(zip(CATEGORIES, ["战斗地图", "区域地图", "世界地图", "NPC 肖像", "生物插画", "地点插画", "手册/信件", "物品插画", "装饰", "未知"]))


class GraphCommand(QUndoCommand):
    def __init__(self, window, before, after, label):
        super().__init__(label)
        self.window = window
        self.before, self.after = [zlib.compress(json.dumps(g.to_dict(), ensure_ascii=False).encode(), 1) for g in (before, after)]

    def apply(self, graph):
        self.window.bundle.graph = Adventure.from_dict(json.loads(zlib.decompress(graph)))
        self.window.refresh()

    def undo(self):
        self.apply(self.before)

    def redo(self):
        self.apply(self.after)


class AdventureWindow(QDialog):
    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.bundle = None
        self.path = None
        self.password = ""
        self.imported = False
        self.map_dirty = False
        self.setWindowTitle("FVTT Map Forge V3 · 冒险分析")
        self.resize(1440, 920)
        self.setMinimumSize(1050, 700)
        self.history = QUndoStack(self)
        self.history.setUndoLimit(100)
        self.jobs = Jobs(self)
        self.jobs.pool.setMaxThreadCount(1)
        self.jobs.failed.connect(lambda message: QMessageBox.warning(self, "冒险处理失败", message))
        self.worker = None
        self.temp = TemporaryDirectory(prefix="mapforge-adventure-")
        self.current_id = ""
        layout = QVBoxLayout(self)
        toolbar = QHBoxLayout()
        for label, callback in [("分析冒险 PDF", self.choose_pdf), ("打开项目", self.choose_project), ("保存冒险", self.save),
                                ("导出冒险包", self.export), ("撤销", self.history.undo), ("重做", self.history.redo)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索人物、地点、编号、原文、素材…")
        self.search.textChanged.connect(self.refresh)
        toolbar.addWidget(self.search, 1)
        layout.addLayout(toolbar)
        split = QSplitter()
        self.tabs = QTabWidget()
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["冒险结构", "来源"])
        self.tree.setColumnWidth(0, 280)
        self.tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.tree.itemSelectionChanged.connect(self.select_tree)
        self.tabs.addTab(self.tree, "结构与实体")
        asset_tab = QWidget()
        al = QVBoxLayout(asset_tab)
        self.filter = QComboBox()
        self.filter.addItem("全部素材", "")
        for category in CATEGORIES:
            self.filter.addItem(CATEGORY_NAMES[category], category)
        self.filter.currentIndexChanged.connect(self.refresh)
        al.addWidget(self.filter)
        self.assets = QListWidget()
        self.assets.setIconSize(QSize(84, 70))
        self.assets.itemSelectionChanged.connect(self.select_asset)
        al.addWidget(self.assets)
        self.tabs.addTab(asset_tab, "素材")
        self.queue = QListWidget()
        self.queue.itemClicked.connect(lambda item: self.select_id(item.data(Qt.ItemDataRole.UserRole)))
        self.tabs.addTab(self.queue, "待审核")
        split.addWidget(self.tabs)
        center = QWidget()
        cl = QVBoxLayout(center)
        self.title = QLabel("打开一本冒险 PDF，建立可审核的冒险结构")
        self.title.setWordWrap(True)
        self.title.setStyleSheet("font-size: 18px; font-weight: 600; padding: 8px;")
        cl.addWidget(self.title)
        self.preview = QLabel("本地分析 · 原文与原图保留 · 自动关系需审核")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(250)
        self.preview.setStyleSheet("background: #181c22; border: 1px solid #3b424a;")
        cl.addWidget(self.preview, 2)
        self.content = QTextBrowser()
        self.content.setOpenExternalLinks(False)
        cl.addWidget(self.content, 1)
        actions = QHBoxLayout()
        for label, callback in [("查看来源", self.go_source), ("修改", self.edit_selected), ("结构修正", lambda: correct_structure(self)), ("手动关联", self.manual_link), ("合并实体", self.merge_selected)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            actions.addWidget(button)
        cl.addLayout(actions)
        actions2 = QHBoxLayout()
        for label, callback in [("打开地图编辑器", self.open_map), ("添加标记", self.add_marker),
                                ("本地标签 OCR", self.ocr), ("裁剪来源页", self.crop_source), ("移除纯色背景", self.remove_background)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            actions2.addWidget(button)
        cl.addLayout(actions2)
        split.addWidget(center)
        side = QWidget()
        sl = QVBoxLayout(side)
        sl.addWidget(QLabel("关系候选 · 审核后参与导出"))
        self.relations = QTreeWidget()
        self.relations.setHeaderLabels(["关系", "置信度", "状态"])
        self.relations.setColumnWidth(0, 240)
        self.relations.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.relations.itemClicked.connect(self.show_relation)
        sl.addWidget(self.relations)
        for label, callback in [("接受选中", lambda: self.review("accepted")), ("拒绝选中", lambda: self.review("rejected")),
                                ("批量接受高置信度 ≥ 90%", lambda: self.review("accepted", True)),
                                ("重跑关联阶段", self.rerun_links), ("生成 / 查看 Journals", self.journals), ("导出诊断", self.debug_export)]:
            button = QPushButton(label)
            button.clicked.connect(callback)
            sl.addWidget(button)
        split.addWidget(side)
        split.setSizes([310, 760, 330])
        layout.addWidget(split, 1)
        footer = QHBoxLayout()
        self.status = QLabel("就绪")
        footer.addWidget(self.status, 1)
        self.progress = QProgressBar()
        self.progress.setMaximumWidth(180)
        footer.addWidget(self.progress)
        cancel = QPushButton("取消分析")
        cancel.clicked.connect(lambda: self.worker.cancel.set() if self.worker else None)
        footer.addWidget(cancel)
        layout.addLayout(footer)
        self.main.undo_stack.indexChanged.connect(self.map_changed)

    def map_changed(self, *_):
        project = self.main.workspace.project
        if self.bundle and project and project.metadata.get("adventure_id") == self.bundle.graph.id:
            self.map_dirty = True

    def choose_project(self):
        if self.jobs.pending or (self.bundle and not self.may_close()):
            return
        path, _ = QFileDialog.getOpenFileName(self, "打开冒险或迁移旧地图项目", "", "项目 (*.fvttmap)")
        if path:
            from app.document.storage import load_adventure, project_version
            legacy = project_version(Path(path)) == 1
            self.jobs.start(lambda: load_adventure(Path(path)), lambda bundle: self.install(bundle, None if legacy else Path(path)))

    @property
    def dirty(self):
        return self.bundle is not None and (self.imported or self.map_dirty or not self.history.isClean())

    def edit(self, label, operation):
        if not self.bundle or self.jobs.pending:
            return
        before = deepcopy(self.bundle.graph)
        try:
            operation(self.bundle.graph)
            self.bundle.graph.validate()
            after = deepcopy(self.bundle.graph)
        except Exception as error:
            self.bundle.graph = before
            QMessageBox.warning(self, "修改失败", str(error))
            return
        self.bundle.graph = before
        self.history.push(GraphCommand(self, before, after, label))

    def choose_pdf(self):
        if self.jobs.pending or (self.bundle and not self.may_close()):
            return
        path, _ = QFileDialog.getOpenFileName(self, "分析冒险 PDF", "", "PDF (*.pdf)")
        if path:
            self.analyze(Path(path))

    def analyze(self, path, password=""):
        if self.jobs.pending:
            return
        self.password = password
        def failed(message):
            if "PDF 需要密码" in message:
                value, ok = QInputDialog.getText(self, "PDF 密码", "输入文档密码", QLineEdit.EchoMode.Password)
                if ok:
                    QTimer.singleShot(0, lambda: self.analyze(path, value))
        # The regular failure handler still retains the actual error in UI/logs.
        import os
        cache_root = Path(os.environ.get("LOCALAPPDATA", self.temp.name)) / "FVTT Map Forge" / "document-cache"
        self.worker = self.jobs.start_analysis(lambda cancel, progress: analyze_adventure(path, password, cancel, progress, cache_root),
                                                self.install, self.on_progress)
        self.worker.signals.failure.connect(failed)

    def on_progress(self, text, value):
        self.status.setText(text)
        self.progress.setValue(value)

    def install(self, bundle, path=None):
        old = self.bundle
        current = self.main.workspace.project
        if old and current and current.metadata.get("adventure_id") == old.graph.id:
            current.metadata.pop("adventure_id", None)
            current.metadata.pop("asset_id", None)
            self.main.files.path = None
            self.main.files.imported = True
        self.bundle, self.path = bundle, path
        self.imported, self.map_dirty = path is None, False
        self.history.clear()
        self.current_id = ""
        self.refresh()
        if bundle.graph.assets:
            self.select_id(bundle.graph.assets[0].id)

    def objects(self):
        if not self.bundle:
            return {}
        g = self.bundle.graph
        return {o.id: o for o in [*g.sections, *g.entities, *g.assets, *g.markers]}

    def refresh(self, *_):
        if not self.bundle:
            return
        g = self.bundle.graph
        query = self.search.text().strip().casefold()
        matches = {o.id for o in g.search(query)} if query else None
        self.tree.blockSignals(True)
        self.tree.clear()
        nodes = {}
        for section in g.sections:
            parent = nodes.get(section.parent_id, self.tree)
            item = QTreeWidgetItem(parent, [section.name, f"p{section.source.page}"])
            item.setData(0, Qt.ItemDataRole.UserRole, section.id)
            nodes[section.id] = item
        root = QTreeWidgetItem(self.tree, ["实体与地图标记"])
        for obj in [*g.entities, *g.markers]:
            label = f"{getattr(obj, 'kind', 'marker')} · {getattr(obj, 'number', '')} {getattr(obj, 'name', getattr(obj, 'label', ''))}"
            item = QTreeWidgetItem(root, [label, f"p{obj.source.page}"])
            item.setData(0, Qt.ItemDataRole.UserRole, obj.id)
            nodes[obj.id] = item
        if matches is not None:
            for key, item in nodes.items():
                item.setHidden(key not in matches)
            for key in matches:
                item = nodes.get(key)
                while item:
                    item.setHidden(False)
                    item = item.parent()
        self.tree.expandAll()
        self.tree.blockSignals(False)
        self.assets.blockSignals(True)
        self.assets.clear()
        for asset in g.assets:
            if (self.filter.currentData() and asset.category != self.filter.currentData()) or (matches is not None and asset.id not in matches):
                continue
            linked = [self.objects().get(r.from_id) for r in g.relationships if r.to_id == asset.id and r.status != "rejected"]
            names = ", ".join(getattr(o, "name", "") for o in linked if o)
            item = QListWidgetItem(f"{asset.name}\n{CATEGORY_NAMES[asset.category]} · p{asset.sources[0].page} · {asset.confidence:.0%}\n{names or '未关联'}")
            pix = QPixmap()
            pix.loadFromData(self.bundle.resources[asset.resource])
            item.setIcon(QIcon(pix.scaled(84, 70, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
            item.setData(Qt.ItemDataRole.UserRole, asset.id)
            self.assets.addItem(item)
        self.assets.blockSignals(False)
        self.relations.clear()
        objects = self.objects()
        for relation in sorted(g.relationships, key=lambda r: (r.status != "proposed", r.confidence)):
            names = [getattr(objects.get(key), "name", getattr(objects.get(key), "label", key[:8])) for key in (relation.from_id, relation.to_id)]
            item = QTreeWidgetItem(self.relations, [f"{relation.kind}\n{names[0]} → {names[1]}", f"{relation.confidence:.0%}", relation.status])
            item.setData(0, Qt.ItemDataRole.UserRole, relation.id)
            item.setToolTip(0, "\n".join(relation.evidence))
            if relation.status == "proposed":
                item.setForeground(1, QColor("#e6b968"))
        self.relations.resizeColumnToContents(1)
        self.queue.clear()
        for _, kind, key, reason in review_queue(g):
            item = QListWidgetItem(f"{reason} · {getattr(objects.get(key), 'name', key[:8])}")
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.queue.addItem(item)
        self.status.setText(f"{g.name} · {sum(len(d.pages) for d in g.documents)} 页 · {len(g.assets)} 素材 · {len(g.entities)} 实体 · {len(g.markers)} 标记 · {len(g.warnings)} 提示")
        if self.current_id in objects:
            self.select_id(self.current_id)

    def select_tree(self):
        selected = self.tree.selectedItems()
        if selected:
            self.select_id(selected[0].data(0, Qt.ItemDataRole.UserRole))

    def select_asset(self):
        item = self.assets.currentItem()
        if item:
            self.select_id(item.data(Qt.ItemDataRole.UserRole))

    def select_id(self, key):
        obj = self.objects().get(key)
        if obj is None:
            relation = next((r for r in self.bundle.graph.relationships if r.id == key), None)
            if relation:
                self.current_id = relation.from_id
                self.content.setPlainText("\n".join(relation.evidence))
            return
        self.current_id = key
        self.title.setText(getattr(obj, "name", getattr(obj, "label", "")))
        text = getattr(obj, "raw_text", getattr(obj, "description", getattr(obj, "caption", "")))
        self.content.setPlainText(text + "\n\n" + "\n".join(getattr(obj, "evidence", [])))
        if hasattr(obj, "resource"):
            pix = QPixmap()
            resource = obj.processed_resource if obj.use_processed and obj.processed_resource else obj.resource
            pix.loadFromData(self.bundle.resources[resource])
            if "map" in obj.category:
                from PySide6.QtGui import QPainter, QPen
                painter = QPainter(pix)
                painter.setPen(QPen(QColor("#d44732"), 3))
                for marker in self.bundle.graph.markers:
                    if marker.asset_id == obj.id:
                        painter.drawEllipse(round(marker.x)-10, round(marker.y)-10, 20, 20)
                        painter.drawText(round(marker.x)+12, round(marker.y), marker.label)
                painter.end()
            self.show_pixmap(pix)
        else:
            self.preview.clear()
            self.preview.setText(f"来源 p{obj.source.page} · 点击“查看来源”核对 PDF")

    def show_pixmap(self, pix):
        self.preview.setPixmap(pix.scaled(self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                          Qt.TransformationMode.SmoothTransformation))

    def source_path(self, source):
        document = next(d for d in self.bundle.graph.documents if d.id == source.document_id)
        if not document.resource:
            raise ValueError("此素材来自旧地图项目，没有原始 PDF。")
        path = Path(self.temp.name) / f"{document.id}.pdf"
        if not path.exists():
            path.write_bytes(self.bundle.resources[document.resource])
        return path

    def source(self):
        obj = self.objects().get(self.current_id)
        return obj.sources[0] if hasattr(obj, "sources") else getattr(obj, "source", None)

    def go_source(self):
        source = self.source()
        if source is None or self.jobs.pending:
            return
        document = next(d for d in self.bundle.graph.documents if d.id == source.document_id)
        if not document.resource:
            self.status.setText("此素材由旧地图项目迁移，没有原始 PDF。")
            return
        path = self.source_path(source)
        page = document.pages[source.page - 1]
        region = Source(source.document_id, source.pdf, source.page, [0, 0, page.width, page.height])
        selected = self.current_id
        def ready(image):
            if self.current_id != selected:
                return
            from PySide6.QtGui import QPainter, QPen
            pix = QPixmap()
            pix.loadFromData(image.data)
            painter = QPainter(pix)
            painter.setPen(QPen(QColor("#ec644b"), 3))
            x0, y0, x1, y1 = source.bbox
            painter.drawRect(round(x0), round(y0), round(x1-x0), round(y1-y0))
            painter.end()
            self.show_pixmap(pix)
            self.title.setText(f"{source.pdf} · 第 {source.page} 页 · 红框为来源")
        self.jobs.start(lambda: render_region(path, region, 72, self.password), ready)

    def edit_selected(self):
        obj = self.objects().get(self.current_id)
        if not obj:
            return
        if hasattr(obj, "category"):
            items = [CATEGORY_NAMES[c] for c in CATEGORIES]
            value, ok = QInputDialog.getItem(self, "素材类别", "人工分类", items, CATEGORIES.index(obj.category), False)
            if ok:
                category = CATEGORIES[items.index(value)]
                self.edit("修改素材类别", lambda g: self.set_asset_category(g, obj.id, category))
            return
        value, ok = QInputDialog.getText(self, "修改名称/标签", "名称不会改变内部 ID", text=getattr(obj, "name", getattr(obj, "label", "")))
        if ok and value.strip():
            self.edit("修改名称", lambda g: setattr(self.objects()[obj.id], "name" if hasattr(obj, "name") else "label", value.strip()))

    @staticmethod
    def set_asset_category(graph, key, category):
        asset = next(a for a in graph.assets if a.id == key)
        asset.category, asset.status, asset.confidence = category, "accepted", 1.0
        asset.evidence = ["人工分类"]

    def show_relation(self, item, _column):
        relation = next(r for r in self.bundle.graph.relationships if r.id == item.data(0, Qt.ItemDataRole.UserRole))
        self.select_id(relation.to_id)
        self.content.append("\n关系依据：\n" + "\n".join(relation.evidence))

    def review(self, status, high=False):
        keys = {item.data(0, Qt.ItemDataRole.UserRole) for item in self.relations.selectedItems()}
        def change(graph):
            for relation in graph.relationships:
                if (high and relation.confidence >= .9 and relation.status == "proposed") or (not high and relation.id in keys):
                    relation.status = status
        self.edit("审核关系", change)

    def manual_link(self):
        if not self.bundle or not self.current_id:
            return
        kinds = ["map_of", "portrait_of", "area_marker", "located_in", "illustrates"]
        kind, ok = QInputDialog.getItem(self, "手动关联", "关系类型（当前对象 → 目标）", kinds, 0, False)
        if not ok:
            return
        objects = [o for key, o in self.objects().items() if key != self.current_id]
        labels = [f"{getattr(o, 'name', getattr(o, 'label', ''))} · {o.id[:8]}" for o in objects]
        if not labels:
            return
        value, ok = QInputDialog.getItem(self, "目标对象", "选择关联目标", labels, 0, False)
        if ok:
            target = objects[labels.index(value)].id
            def change(graph):
                manual_relationship(graph, self.current_id, target, kind)
            self.edit("添加关联", change)

    def merge_selected(self):
        keys = [item.data(0, Qt.ItemDataRole.UserRole) for item in self.tree.selectedItems()]
        entities = {e.id for e in self.bundle.graph.entities} if self.bundle else set()
        keys = [key for key in keys if key in entities]
        if len(keys) != 2:
            self.status.setText("在结构树中按 Ctrl 选择两个同类型实体；合并后可撤销分离。")
            return
        self.edit("合并实体", lambda graph: merge_entities(graph, keys[0], keys[1]))

    def rerun_links(self):
        def change(graph):
            for doc in graph.documents:
                classify_assets([a for a in graph.assets if a.sources[0].document_id == doc.id], doc)
            link_portraits(graph)
            link_maps(graph)
            link_markers(graph)
        self.edit("重跑分类与关联", change)

    def open_map(self):
        asset = next((a for a in self.bundle.graph.assets if a.id == self.current_id), None) if self.bundle else None
        if not asset or self.jobs.pending:
            return
        current = self.main.workspace.project
        same_adventure = current and current.metadata.get("adventure_id") == self.bundle.graph.id
        if not same_adventure and not self.main.files.may_replace(lambda: self.open_map()):
            return
        if asset.id not in self.bundle.maps:
            self.bundle.maps[asset.id] = Project(asset.name, from_bytes(self.bundle.resources[asset.resource]),
                                                metadata={"adventure_id": self.bundle.graph.id, "asset_id": asset.id})
            self.map_dirty = True
        if not any(s.asset_id == asset.id for s in self.bundle.graph.scenes):
            self.edit("创建地图场景", lambda graph: graph.scenes.append(SceneReference(new_id(), asset.id, asset.name)))
        self.main.files.install(self.bundle.maps[asset.id])
        self.hide()
        self.main.raise_()

    def add_marker(self):
        asset = next((a for a in self.bundle.graph.assets if a.id == self.current_id), None) if self.bundle else None
        if not asset:
            self.status.setText("先选择地图素材。")
            return
        value, ok = QInputDialog.getText(self, "添加原图标记", f"输入 标签, X, Y；原图 {asset.width} × {asset.height}")
        if ok:
            def change(graph):
                label, x, y = [s.strip() for s in value.split(",")]
                graph.markers.append(Marker(new_id(), asset.id, label, float(x), float(y), asset.sources[0], 1, ["人工原图坐标"]))
                link_markers(graph)
            self.edit("添加地图标记", change)

    def ocr(self):
        asset = next((a for a in self.bundle.graph.assets if a.id == self.current_id), None) if self.bundle else None
        if not asset or self.jobs.pending:
            return
        import shutil
        executable = shutil.which("tesseract")
        if not executable:
            executable, _ = QFileDialog.getOpenFileName(self, "选择本地 Tesseract（可选 OCR）", "", "Tesseract (tesseract.exe)")
        if not executable:
            return
        self.worker = self.jobs.start_analysis(lambda cancel, progress: tesseract_labels(self.bundle.resources[asset.resource], executable, cancel),
             lambda rows: QTimer.singleShot(0, lambda: self.apply_ocr(asset.id, rows)), self.on_progress)

    def apply_ocr(self, key, rows):
        def change(graph):
            asset = next(a for a in graph.assets if a.id == key)
            add_ocr_markers(graph, asset, rows)
            link_markers(graph)
        self.edit("本地 OCR 标记", change)

    def crop_source(self):
        source = self.source()
        if not source or self.jobs.pending:
            return
        doc = next(d for d in self.bundle.graph.documents if d.id == source.document_id)
        if not doc.resource:
            self.status.setText("此素材没有 PDF 来源，可在地图工作台裁剪。")
            return
        page = doc.pages[source.page-1]
        full = Source(source.document_id, source.pdf, source.page, [0, 0, page.width, page.height])
        path = self.source_path(source)
        def ready(image):
            dialog = CropDialog(image, self)
            if dialog.exec() == QDialog.DialogCode.Accepted:
                box = [v / 2 for v in dialog.box]
                cropped = Source(source.document_id, source.pdf, source.page, box)
                QTimer.singleShot(0, lambda: self.commit_crop(path, cropped))
        self.jobs.start(lambda: render_region(path, full, 144, self.password), ready)

    def commit_crop(self, path, source):
        # Rendering must remain in the serial background worker.
        temporary_graph = deepcopy(self.bundle.graph)
        resources = dict(self.bundle.resources)
        def work():
            return add_crop(temporary_graph, resources, path, source, password=self.password)
        def ready(asset):
            self.bundle.resources.update(resources)
            QTimer.singleShot(0, lambda: self.edit("手工裁剪素材", lambda graph: graph.assets.append(asset) if all(a.id != asset.id for a in graph.assets) else None))
        self.jobs.start(work, ready)

    def remove_background(self):
        asset = next((a for a in self.bundle.graph.assets if a.id == self.current_id), None) if self.bundle else None
        if not asset or self.jobs.pending:
            return
        if asset.processed_resource:
            self.edit("切换原图/处理图", lambda graph: setattr(next(a for a in graph.assets if a.id == asset.id), "use_processed", not asset.use_processed))
            return
        def ready(data):
            key = f"processed/{asset.id}.png"
            self.bundle.resources[key] = data
            def change(graph):
                selected = next(a for a in graph.assets if a.id == asset.id)
                selected.processed_resource, selected.use_processed = key, True
            QTimer.singleShot(0, lambda: self.edit("移除边缘纯色背景", change))
        self.jobs.start(lambda: remove_flat_background(self.bundle.resources[asset.resource]), ready)

    def journals(self):
        if not self.bundle or self.jobs.pending:
            return
        from app.document.journals import build_journals
        from app.ui.journal_dialog import JournalDialog
        if not self.bundle.graph.journals:
            value, ok = QInputDialog.getItem(self, "Journal 分组", "候选结构", ["每个地点一本，多页", "每个章节段落独立一本"], 0, False)
            if not ok:
                return
            self.edit("生成 Journal 候选", lambda graph: build_journals(graph, "location" if value.startswith("每个地点") else "section"))
        JournalDialog(self).exec()

    def save(self, *_args, on_success=None):
        if not self.bundle or self.jobs.pending or self.main.jobs.pending:
            return
        from app.document.storage import save_adventure
        target = self.path
        if target is None:
            path, _ = QFileDialog.getSaveFileName(self, "保存冒险项目", f"{self.bundle.graph.name}.fvttmap", "冒险项目 (*.fvttmap)")
            if not path:
                return
            target = Path(path).with_suffix(".fvttmap")
        snapshot = deepcopy(self.bundle)
        identity = self.bundle
        def ready(_):
            if self.bundle is not identity:
                return
            self.path = target
            if self.bundle == snapshot:
                self.imported = self.map_dirty = False
                self.history.setClean()
                current = self.main.workspace.project
                if current and current.metadata.get("adventure_id") == self.bundle.graph.id:
                    self.main.undo_stack.setClean()
                    self.main.files.imported = False
                    self.main.setWindowModified(False)
                self.status.setText(f"冒险项目已保存：{target}")
                if on_success:
                    QTimer.singleShot(0, on_success)
            else:
                self.status.setText("保存已完成，但保存期间有新修改；当前内容仍标记为未保存。")
        self.jobs.start(lambda: save_adventure(snapshot, target), ready)

    def export(self):
        if not self.bundle or self.jobs.pending:
            return
        from app.foundry.adventure_exporter import export_adventure
        version, ok = QInputDialog.getItem(self, "Foundry 版本", "目标版本", ["14", "13"], 0, False)
        if not ok:
            return
        folder, ok = QInputDialog.getText(self, "资源目录", "Foundry User Data 相对路径", text="uploads/map-forge/adventure")
        if not ok:
            return
        target, _ = QFileDialog.getSaveFileName(self, "选择新的导出目录名", "adventure-export", "目录 (*)")
        if target:
            snapshot = deepcopy(self.bundle)
            self.jobs.start(lambda: export_adventure(snapshot, Path(target), folder, int(version)),
                            lambda path: QMessageBox.information(self, "冒险包已导出", f"{path}\n按包内导入说明上传资源并运行导入宏。"))

    def debug_export(self):
        if not self.bundle:
            return
        path, _ = QFileDialog.getSaveFileName(self, "导出结构诊断", "adventure-structure.json", "JSON (*.json)")
        if path:
            import json
            Path(path).write_text(json.dumps(self.bundle.graph.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    def may_close(self, continuation=None):
        if self.jobs.pending:
            self.status.setText("请先取消或等待当前分析完成。")
            return False
        if not self.dirty:
            return True
        answer = QMessageBox.question(self, "保存冒险？", "冒险结构或地图有未保存修改。", QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel)
        if answer == QMessageBox.StandardButton.Save:
            self.save(on_success=continuation)
            return False
        return answer == QMessageBox.StandardButton.Discard

    def reject(self):
        # Closing this view leaves the project in the main application.
        self.hide()
