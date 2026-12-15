"""Portable ZIP container, versioned manifest and atomic replacement."""
import json
import logging
import os
import tempfile
import zipfile
from pathlib import Path

from app.grid.grid_model import Grid
from app.image.image_loader import from_bytes
from app.project.project_model import Project
from app.walls.wall_model import Wall

MAX_IMAGE_BYTES = 800_000_000
MAX_MANIFEST_BYTES = 32_000_000


def save_project(project: Project, path: Path) -> None:
    project.validate()
    asset_path = f"assets/map.{project.image.extension}"
    manifest = {
        "projectVersion": project.version, "name": project.name,
        "map": {"asset": asset_path, "width": project.image.width, "height": project.image.height,
                "format": project.image.format, "metadata": project.image.metadata},
        "grid": project.grid.to_dict(), "walls": [w.to_dict() for w in project.walls.values()],
        "metadata": project.metadata,
    }
    encoded = json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w+b") as stream:
            with zipfile.ZipFile(stream, "w") as archive:
                archive.writestr("project.json", encoded, compress_type=zipfile.ZIP_DEFLATED)
                archive.writestr(asset_path, project.image.data, compress_type=zipfile.ZIP_STORED)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    logging.getLogger(__name__).info("Saved project %s: %d walls", path, len(project.walls))


def load_project(path: Path) -> Project:
    with zipfile.ZipFile(path) as archive:
        if archive.getinfo("project.json").file_size > MAX_MANIFEST_BYTES:
            raise ValueError("项目数据过大。")
        manifest = json.loads(archive.read("project.json"))
        if manifest.get("projectVersion") != 1:
            raise ValueError(f"不支持项目版本 {manifest.get('projectVersion')}，请使用较新版程序。")
        info = manifest["map"]
        asset_path = info["asset"]
        if asset_path not in {"assets/map.png", "assets/map.jpg", "assets/map.webp"}:
            raise ValueError("项目图像路径无效。")
        if archive.getinfo(asset_path).file_size > MAX_IMAGE_BYTES:
            raise ValueError("项目图像文件过大。")
        asset = from_bytes(archive.read(asset_path), info.get("metadata", {}))
    if (asset.width, asset.height) != (info["width"], info["height"]):
        raise ValueError("项目声明的尺寸与内嵌地图不符。")
    rows = manifest.get("walls", [])
    if len(rows) > 100_000:
        raise ValueError("项目包含超过 100000 条墙段。")
    walls = [Wall.from_dict(row) for row in rows]
    if len({w.id for w in walls}) != len(walls):
        raise ValueError("项目含有重复墙段标识。")
    project = Project(manifest["name"], asset, Grid.from_dict(manifest["grid"]),
                      {w.id: w for w in walls}, manifest.get("metadata", {}))
    project.validate()
    logging.getLogger(__name__).info("Loaded project %s: %d walls", path, len(walls))
    return project
