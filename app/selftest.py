"""Frozen executable integration probe: no Python installation is needed to run it."""
import io
import json
import sys
import tempfile
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw

from app.foundry.alignment import alignment_for
from app.foundry.exporter import export_scene
from app.foundry.scene_model import SceneModel
from app.grid.detector import detect_grid
from app.image.image_loader import from_bytes
from app.image.image_utils import crop_geometry
from app.pdf.extractor import extract_image, list_images
from app.pdf.renderer import render_page
from app.project.project_io import load_project, save_project
from app.project.project_model import Project
from app.walls.wall_model import Wall


def run_selftest(report_path: Path) -> int:
    checks = []
    report = {"frozen": bool(getattr(sys, "frozen", False)), "checks": checks, "passed": False}
    try:
        with tempfile.TemporaryDirectory(prefix="map-forge-selftest-") as directory:
            root = Path(directory)
            image = Image.new("RGB", (800, 640), (210, 205, 185))
            draw = ImageDraw.Draw(image)
            for x in range(23, 800, 80):
                draw.line((x, 0, x, 640), fill=(100, 100, 100))
            for y in range(37, 640, 80):
                draw.line((0, y, 800, y), fill=(100, 100, 100))
            buffer = io.BytesIO()
            image.save(buffer, "PNG")
            asset = from_bytes(buffer.getvalue())
            estimate = detect_grid(asset)
            assert estimate.grid.grid_size == 80
            assert (estimate.grid.offset_x, estimate.grid.offset_y) == (23, 37)
            checks.append("OpenCV square grid estimation")
            walls = [Wall(100, 200, 400, 200, kind) for kind in ("wall", "door", "secret")]
            project = Project("Frozen self-test", asset, estimate.grid, {wall.id: wall for wall in walls})
            save_project(project, root / "test.fvttmap")
            assert load_project(root / "test.fvttmap") == project
            checks.append("Portable project roundtrip")
            cropped, grid, pieces = crop_geometry(project, (50, 100, 500, 400))
            assert (cropped.width, cropped.height) == (450, 300)
            assert all(w.a == (50, 100) for w in pieces.values())
            checks.append("Crop and geometry transformation")
            pdf_path = root / "map.pdf"
            with pymupdf.open() as pdf:
                page = pdf.new_page(width=400, height=320)
                page.insert_image(page.rect, stream=asset.data)
                page.draw_rect(pymupdf.Rect(20, 20, 100, 100), color=(1, 0, 0))
                pdf.save(pdf_path)
            extracted = extract_image(pdf_path, list_images(pdf_path)[0])
            rendered = render_page(pdf_path, 1, 144)
            assert (extracted.width, extracted.height) == (800, 640)
            assert (rendered.width, rendered.height) == (800, 640)
            checks.append("PyMuPDF extraction and composite rendering")
            scene = SceneModel.from_project(project)
            plan = alignment_for(scene)
            for version in (13, 14):
                target = export_scene(scene, root / f"v{version}", "uploads/selftest", version, optimized=True)
                payload = json.loads((target / "scene.json").read_text(encoding="utf-8"))
                assert [w["door"] for w in payload["walls"]] == [0, 1, 2]
                assert payload["walls"][0]["c"][:2] == list(plan.point(walls[0].a))
                with Image.open(target / "assets/map.webp") as webp:
                    assert webp.size == (plan.width, plan.height)
                checks.append(f"Foundry {version} adapter, WebP and coordinates")
            from app.v2_selftest import run_v2_checks
            run_v2_checks(root,checks)
            from app.v3_selftest import run_v3_checks
            run_v3_checks(root, checks)
        report["passed"] = True
    except Exception as error:
        import traceback
        report["error"] = str(error)
        report["traceback"] = traceback.format_exc()
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if report["passed"] else 1
