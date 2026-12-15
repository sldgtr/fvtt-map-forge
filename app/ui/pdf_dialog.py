"""Serial PDF jobs, page browser, embedded raster list and render/crop workflow."""
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.image.image_utils import crop_image
from app.pdf.extractor import extract_image, list_images, page_count
from app.pdf.renderer import render_page
from app.ui.crop_dialog import CropDialog
from app.ui.map_workspace import MapWorkspace
from app.ui.workers import Jobs


class PdfDialog(QDialog):
    def __init__(self, path: Path, parent=None) -> None:
        super().__init__(parent)
        self.path, self.password = path, ""
        self.result_image = None
        self.entries = []
        self._reject_pending = False
        self.setWindowTitle(f"PDF 地图导入 — {path.name}")
        self.resize(1200, 820)
        layout = QVBoxLayout(self)
        nav = QHBoxLayout()
        self.previous = QPushButton("上一页")
        self.next = QPushButton("下一页")
        self.page = QSpinBox()
        self.page.setRange(1, 1)
        self.page_label = QLabel("/ — 页")
        self.dpi = QSpinBox()
        self.dpi.setRange(50, 600)
        self.dpi.setValue(150)
        self.dpi.setSuffix(" DPI")
        self.render = QPushButton("高分辨率渲染 → 裁剪")
        for widget in (self.previous, self.page, self.page_label, self.next, self.dpi, self.render):
            nav.addWidget(widget)
        nav.addStretch()
        layout.addLayout(nav)
        splitter = QSplitter()
        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.addWidget(QLabel("本页内嵌图像 / 全文扫描结果"))
        self.images = QListWidget()
        side_layout.addWidget(self.images)
        self.scan = QPushButton("扫描全 PDF 内嵌图像")
        self.extract = QPushButton("提取选中原图 → 预览 / 裁剪")
        side_layout.addWidget(self.scan)
        side_layout.addWidget(self.extract)
        hint = QLabel("原图提取保留原始压缩数据；透明蒙版会合成 PNG。\n\n矢量、文字或拼合地图请使用页面渲染。")
        hint.setWordWrap(True)
        side_layout.addWidget(hint)
        splitter.addWidget(side)
        self.preview = MapWorkspace()
        self.preview.show_grid(False)
        splitter.addWidget(self.preview)
        splitter.setSizes([320, 850])
        layout.addWidget(splitter)
        self.status = QLabel("正在打开 PDF…")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.jobs = Jobs(self)
        self.jobs.pool.setMaxThreadCount(1)  # PyMuPDF calls must not overlap.
        self.jobs.busy_changed.connect(self.busy_changed)
        self.jobs.failed.connect(self.failed)
        self.previous.clicked.connect(lambda: self.page.setValue(self.page.value() - 1))
        self.next.clicked.connect(lambda: self.page.setValue(self.page.value() + 1))
        self.page.valueChanged.connect(self.load_page)
        self.render.clicked.connect(self.render_selected)
        self.scan.clicked.connect(lambda: self.jobs.start(lambda: list_images(path, password=self.password), self.set_entries))
        self.extract.clicked.connect(self.extract_selected)
        QTimer.singleShot(0, self.inspect)

    def inspect(self) -> None:
        def ready(count: int) -> None:
            if count < 1:
                raise ValueError("PDF 没有页面。")
            self.page.setMaximum(count)
            self.page_label.setText(f"/ {count} 页")
            self.load_page()
        self.jobs.start(lambda: page_count(self.path, self.password), ready)

    def busy_changed(self, busy: bool) -> None:
        for widget in (self.previous, self.next, self.page, self.dpi, self.render, self.scan, self.extract):
            widget.setEnabled(not busy)
        if busy:
            self.status.setText("正在处理 PDF，请稍候…")
        else:
            self.status.setText(f"第 {self.page.value()} 页 · 可提取内嵌图像，或渲染完整页面后裁剪。")
            if self.result_image is not None:
                super().accept()
            elif self._reject_pending:
                super().reject()

    def failed(self, message: str) -> None:
        if "PDF 需要密码" in message:
            password, ok = QInputDialog.getText(self, "PDF 密码", message, QLineEdit.EchoMode.Password)
            if ok:
                self.password = password
                QTimer.singleShot(0, self.inspect)
            else:
                self.reject()
        else:
            QMessageBox.warning(self, "PDF 操作失败", message)

    def load_page(self, *_args) -> None:
        page = self.page.value()
        def read():
            return (render_page(self.path, page, 100, self.password, preview=True),
                    list_images(self.path, page, self.password))
        def ready(result) -> None:
            asset, entries = result
            self.preview.set_image(asset)
            self.set_entries(entries)
        self.jobs.start(read, ready)

    def set_entries(self, entries) -> None:
        self.entries = entries
        self.images.clear()
        for entry in entries:
            mask = " · 透明蒙版" if entry.smask else ""
            self.images.addItem(f"第 {entry.page} 页 · 图像 {entry.xref}\n{entry.width} × {entry.height} px{mask}")
        if entries:
            self.images.setCurrentRow(0)

    def render_selected(self) -> None:
        page, dpi = self.page.value(), self.dpi.value()
        self.jobs.start(lambda: render_page(self.path, page, dpi, self.password), self.choose_crop)

    def extract_selected(self) -> None:
        row = self.images.currentRow()
        if row < 0:
            self.status.setText("请选择一幅内嵌图像；本页没有原图时，请使用页面渲染。")
            return
        entry = self.entries[row]
        self.jobs.start(lambda: extract_image(self.path, entry, self.password), self.choose_crop)

    def choose_crop(self, asset) -> None:
        dialog = CropDialog(asset, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            box = dialog.box
            if box == (0, 0, asset.width, asset.height):
                self.result_image = asset
                QTimer.singleShot(0, lambda: self.busy_changed(bool(self.jobs.pending)))
            else:
                self.jobs.start(lambda: crop_image(asset, box), self.store_image)

    def store_image(self, asset) -> None:
        self.result_image = asset

    def reject(self) -> None:
        if self.jobs.pending:
            self._reject_pending = True
            self.status.setText("当前 PDF 操作结束后关闭…")
            return
        super().reject()
