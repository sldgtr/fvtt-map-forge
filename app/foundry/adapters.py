"""Only this module contains Foundry-version-specific field mappings."""
import hashlib
import uuid
from dataclasses import asdict

from app.foundry.alignment import Alignment
from app.foundry.scene_model import SceneModel


def document_id(internal_id: str) -> str:
    return hashlib.sha256(internal_id.encode("utf-8")).hexdigest()[:16]


def journal_data(journal, version: int) -> dict:
    adapter_for(version)
    return {"_id": document_id(journal.id), "name": journal.title, "ownership": {"default": 0},
            "pages": [{"_id": document_id(page.id), "name": page.title, "type": "text", "sort": i * 100000,
                       "text": {"content": page.html, "format": 1}, "title": {"show": True, "level": 1},
                       "ownership": {"default": 0},
                       "flags": {"fvtt-map-forge": {"source": asdict(page.source), "audience": page.audience}}}
                      for i, page in enumerate(journal.pages)],
            "flags": {"fvtt-map-forge": {"internalId": journal.id, "targetFoundry": version}}}


def coordinate_rounding_error(scene: SceneModel, alignment: Alignment) -> float:
    values = [v for wall in scene.walls for point in (wall.a, wall.b) for v in alignment.point(point)]
    return max((abs(v - round(v)) for v in values), default=0)


class FoundryV13Adapter:
    version = 13

    def convert(self, scene: SceneModel, alignment: Alignment, image_path: str) -> dict:
        walls = []
        for wall in scene.walls:
            a, b = alignment.point(wall.a), alignment.point(wall.b)
            coordinates = [round(v) for v in (*a, *b)]
            if coordinates[:2] == coordinates[2:]:
                raise ValueError(f"墙段 {wall.id} 在整数像素下长度为零，请放大或删除该段后导出。")
            walls.append({"_id": hashlib.sha256(wall.id.encode("utf-8")).hexdigest()[:16],
                          "c": coordinates, "move": 20, "light": 20, "sight": 20, "sound": 20,
                          "dir": 0, "door": {"wall": 0, "door": 1, "secret": 2}[wall.type], "ds": 0})
        data = {
            "name": scene.name, "width": alignment.width, "height": alignment.height,
            "padding": 0, "background": {"src": image_path},
            "grid": {"type": 1, "size": alignment.grid_size, "distance": scene.grid.distance,
                     "units": scene.grid.units, "color": "#000000", "alpha": 0.25},
            "walls": walls, "active": False, "navigation": False, "tokenVision": True,
            "flags": {"fvtt-map-forge": {"exportVersion": 1, "targetFoundry": self.version,
                                        "transform": alignment.to_dict(),
                                        "wallCoordinateMaxErrorPx": coordinate_rounding_error(scene, alignment)}},
        }
        if scene.journal_id:
            data["journal"] = document_id(scene.journal_id)
        if scene.notes:
            data["notes"] = [{"_id": document_id(note.id), "entryId": document_id(note.journal_id),
                              "pageId": document_id(note.page_id), "text": note.label,
                              "x": round(alignment.point((note.x, note.y))[0]),
                              "y": round(alignment.point((note.x, note.y))[1]),
                              "texture": {"src": "icons/svg/book.svg"}, "iconSize": 40,
                              "global": False} for note in scene.notes]
        return data


class FoundryV14Adapter(FoundryV13Adapter):
    version = 14

    def convert(self, scene: SceneModel, alignment: Alignment, image_path: str) -> dict:
        data = super().convert(scene, alignment, image_path)
        background = data.pop("background")
        level_id = uuid.uuid4().hex[:16]
        data["levels"] = [{"_id": level_id, "name": "Map", "background": background, "sort": 0}]
        data["initialLevel"] = level_id
        for wall in data["walls"]:
            wall["levels"] = [level_id]
        for note in data.get("notes", []):
            note["levels"] = [level_id]
        return data


def adapter_for(version: int):
    if version == 13:
        return FoundryV13Adapter()
    if version == 14:
        return FoundryV14Adapter()
    raise ValueError(f"不支持 Foundry {version}；请选择 13 或 14。")
