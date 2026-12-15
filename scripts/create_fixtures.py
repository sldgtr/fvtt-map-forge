"""Original synthetic test art. No copyrighted maps required."""
import random
from pathlib import Path

from PIL import Image, ImageDraw


def make_map(path: Path, size: int = 80, offset: tuple[int, int] = (23, 37),
             faint: bool = False, occluded: bool = False) -> None:
    rng = random.Random(42)
    im = Image.new("RGB", (1280, 960), (216, 207, 185))
    draw = ImageDraw.Draw(im)
    for _ in range(220):
        x, y = rng.randrange(1280), rng.randrange(960)
        radius = rng.randrange(5, 45)
        draw.ellipse((x, y, x + radius, y + radius), fill=(rng.randrange(180, 218), 198, 173))
    draw.rectangle((170, 135, 1090, 810), fill=(187, 177, 154), outline=(64, 66, 63), width=14)
    draw.rectangle((390, 135, 410, 600), fill=(64, 66, 63))
    draw.rectangle((740, 340, 1090, 358), fill=(64, 66, 63))
    color = (168, 161, 144) if faint else (112, 115, 108)
    for x in range(offset[0], 1280, size):
        draw.line((x, 0, x, 960), fill=color)
    for y in range(offset[1], 960, size):
        draw.line((0, y, 1280, y), fill=color)
    if occluded:
        for _ in range(15):
            x, y = rng.randrange(1100), rng.randrange(800)
            draw.ellipse((x, y, x + 110, y + 80), fill=(78, 103, 81))
    draw.text((190, 160), "MAP FORGE / SYNTHETIC DUNGEON", fill=(245, 234, 200))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


if __name__ == "__main__":
    make_map(Path("resources/demo-map.png"))
    make_map(Path("resources/faint-grid.jpg"), faint=True, occluded=True)
