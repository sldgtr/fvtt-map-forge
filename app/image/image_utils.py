import io
from dataclasses import replace

from app.grid.grid_model import Grid
from app.image.image_loader import MapImage, from_bytes
from app.project.project_model import Project
from app.walls.wall_model import Wall


def clip_wall(wall: Wall, box: tuple[int, int, int, int]) -> Wall | None:
    """Liang-Barsky clipping, followed by translation into the crop's pixel space."""
    left, top, right, bottom = box
    dx, dy = wall.x2 - wall.x1, wall.y2 - wall.y1
    enter, leave = 0.0, 1.0
    for p, q in ((-dx, wall.x1 - left), (dx, right - wall.x1),
                 (-dy, wall.y1 - top), (dy, bottom - wall.y1)):
        if p == 0:
            if q < 0:
                return None
        elif p < 0:
            enter = max(enter, q / p)
        else:
            leave = min(leave, q / p)
        if enter >= leave:
            return None
    coords = (round(wall.x1 + enter * dx - left), round(wall.y1 + enter * dy - top),
              round(wall.x1 + leave * dx - left), round(wall.y1 + leave * dy - top))
    if coords[:2] == coords[2:]:
        return None
    return replace(wall, x1=coords[0], y1=coords[1], x2=coords[2], y2=coords[3])


def crop_image(asset: MapImage, box: tuple[int, int, int, int]) -> MapImage:
    left, top, right, bottom = box
    if not (0 <= left < right <= asset.width and 0 <= top < bottom <= asset.height):
        raise ValueError("裁剪区域无效或超出地图。")
    with asset.open() as image:
        crop = image.crop(box)
        out = io.BytesIO()
        crop.save(out, "PNG")
    metadata = dict(asset.metadata)
    metadata["crops"] = [*metadata.get("crops", []), list(box)]
    return from_bytes(out.getvalue(), metadata)


def crop_geometry(project: Project, box: tuple[int, int, int, int]) -> tuple[MapImage, Grid, dict[str, Wall]]:
    image = crop_image(project.image, box)
    grid = replace(project.grid, offset_x=(project.grid.offset_x - box[0]) % project.grid.grid_size,
                   offset_y=(project.grid.offset_y - box[1]) % project.grid.grid_size)
    walls = {}
    for wall in project.walls.values():
        clipped = clip_wall(wall, box)
        if clipped:
            walls[clipped.id] = clipped
    return image, grid, walls
