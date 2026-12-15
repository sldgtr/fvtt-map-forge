"""Manual performance probe; writes evidence without claiming universal timing."""
import json
import time
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtWidgets import QApplication

from app.image.image_loader import load_image
from app.project.project_model import Project
from app.ui.map_workspace import MapWorkspace
from app.walls.wall_model import Wall


def main() -> None:
    output = Path("test-output")
    output.mkdir(exist_ok=True)
    image_path = output / "large-map.jpg"
    image = Image.new("RGB", (12000, 8000), (200, 196, 180))
    draw = ImageDraw.Draw(image)
    for x in range(0, 12000, 100):
        draw.line((x, 0, x, 8000), fill=(120, 120, 120))
    for y in range(0, 8000, 100):
        draw.line((0, y, 12000, y), fill=(120, 120, 120))
    image.save(image_path, quality=90)
    image.close()
    start = time.perf_counter()
    asset = load_image(image_path)
    decode = time.perf_counter() - start
    walls = [Wall((i % 50) * 200, (i // 50) * 160,
                  (i % 50) * 200 + 150, (i // 50) * 160 + 120) for i in range(2000)]
    app = QApplication([])
    view = MapWorkspace()
    view.resize(1300, 850)
    view.show()
    start = time.perf_counter()
    project = Project("Large map", asset, walls={wall.id: wall for wall in walls})
    view.set_project(project)
    app.processEvents()
    display = time.perf_counter() - start
    expected = [wall.coordinates for wall in walls]
    start = time.perf_counter()
    for i in range(50):
        view.zoom(1.05 if i % 2 else 1 / 1.05)
        view.horizontalScrollBar().setValue(view.horizontalScrollBar().value() + 2)
        app.processEvents()
    navigate = time.perf_counter() - start
    assert [wall.coordinates for wall in project.walls.values()] == expected
    assert view.map_item.pixmap().width() <= 3072
    result = {"source_size": [12000, 8000], "walls": 2000,
              "preview_size": [view.map_item.pixmap().width(), view.map_item.pixmap().height()],
              "decode_and_preview_seconds": round(decode, 3), "display_seconds": round(display, 3),
              "50_zoom_pan_cycles_seconds": round(navigate, 3), "coordinates_unchanged": True}
    (output / "performance.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    view.grab().save(str(output / "large-map-view.png"))
    print(json.dumps(result))
    view.close()


if __name__ == "__main__":
    main()
