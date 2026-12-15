import io
from pathlib import Path

import pymupdf
from PIL import Image

from app.grid.grid_model import Grid
from app.image.image_loader import load_image
from app.image.image_utils import crop_geometry
from app.pdf.extractor import extract_image, list_images, page_count
from app.pdf.renderer import render_page
from app.project.project_model import Project
from app.walls.wall_model import Wall


def make_pdf(path: Path) -> bytes:
    data = Path("resources/faint-grid.jpg").read_bytes()
    with pymupdf.open() as doc:
        page = doc.new_page(width=640, height=520)
        page.insert_image(pymupdf.Rect(0, 20, 640, 500), stream=data)
        page.insert_text((30, 15), "SYNTHETIC PDF / VECTOR AND RASTER MAP", fontsize=10)
        page.draw_rect(pymupdf.Rect(20, 40, 150, 140), color=(1, 0, 0), width=3)
        page2 = doc.new_page(width=400, height=500)
        page2.draw_rect(pymupdf.Rect(50, 50, 350, 450), color=(0, 0, 1))
        page2.insert_text((80, 100), "Vector only page")
        page2.set_rotation(90)
        doc.save(path)
    return data


def test_pdf_extract_preserves_jpeg_and_render_includes_vectors(tmp_path):
    path = tmp_path / "module.pdf"
    original = make_pdf(path)
    assert page_count(path) == 2
    entries = list_images(path)
    assert len(entries) == 1
    asset = extract_image(path, entries[0])
    assert asset.data == original
    assert asset.metadata["page"] == 1
    rendered = render_page(path, 1, 144)
    assert (rendered.width, rendered.height) == (1280, 1040)
    with rendered.open() as image:
        r, g, b = image.convert("RGB").getpixel((40, 150))
        assert r > 200 and g < 80 and b < 80
    rotated = render_page(path, 2, 72)
    assert (rotated.width, rotated.height) == (500, 400)


def test_crop_clips_and_translates_grid_and_walls():
    a = Wall(0, 100, 400, 100)
    b = Wall(10, 10, 20, 20)
    project = Project("Crop", load_image(Path("resources/demo-map.png")), Grid(grid_size=80, offset_x=23, offset_y=37), {a.id: a, b.id: b})
    image, grid, walls = crop_geometry(project, (50, 60, 350, 300))
    assert (image.width, image.height) == (300, 240)
    assert walls[a.id].coordinates == (0, 40, 300, 40)
    assert b.id not in walls
    assert (grid.offset_x, grid.offset_y) == (53, 57)
    assert project.image.width == 1280


def test_pdf_soft_mask_extraction(tmp_path):
    png = io.BytesIO()
    Image.new("RGBA", (100, 100), (240, 40, 20, 128)).save(png, "PNG")
    path = tmp_path / "alpha.pdf"
    with pymupdf.open() as doc:
        page = doc.new_page()
        page.insert_image(pymupdf.Rect(0, 0, 100, 100), stream=png.getvalue())
        doc.save(path)
    asset = extract_image(path, list_images(path)[0])
    assert asset.metadata["soft_mask_applied"] is True
    with asset.open() as im:
        assert im.mode == "RGBA"
        assert abs(im.getpixel((30, 30))[3] - 128) <= 1


def test_pdf_browser_render_crop_gui(qtbot, tmp_path, monkeypatch):
    from PySide6.QtCore import QPointF, Qt, QTimer

    from app.ui.crop_dialog import CropDialog
    from app.ui.pdf_dialog import PdfDialog
    path = tmp_path / "browser.pdf"
    make_pdf(path)
    dialog = PdfDialog(path)
    qtbot.addWidget(dialog)
    dialog.show()
    qtbot.waitUntil(lambda: dialog.preview.asset is not None and not dialog.jobs.pending, timeout=15000)
    assert len(dialog.entries) == 1
    Path("test-output").mkdir(exist_ok=True)
    dialog.grab().save("test-output/pdf-browser.png")
    original_exec = CropDialog.exec
    def driven_crop(self):
        def drive():
            view = self.view
            qtbot.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=view.mapFromScene(QPointF(50, 70)))
            qtbot.mouseMove(view.viewport(), pos=view.mapFromScene(QPointF(900, 700)))
            qtbot.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=view.mapFromScene(QPointF(900, 700)))
            self.grab().save("test-output/pdf-crop.png")
            self.accept()
        QTimer.singleShot(60, drive)
        return original_exec(self)
    monkeypatch.setattr(CropDialog, "exec", driven_crop)
    qtbot.mouseClick(dialog.render, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: dialog.result_image is not None and not dialog.jobs.pending, timeout=15000)
    assert abs(dialog.result_image.width - 850) < 4
    assert abs(dialog.result_image.height - 630) < 4
    assert dialog.result_image.metadata["method"] == "page_render"
    assert dialog.result_image.metadata["page"] == 1
    assert "crops" in dialog.result_image.metadata
