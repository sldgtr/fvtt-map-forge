"""Portable V3 ZIP container, legacy migration, validated paths and atomic writes."""
import json
import os
import tempfile
import zipfile
from copy import deepcopy
from hashlib import sha256
from pathlib import Path, PurePosixPath

from app.document.models import (
    Adventure,
    Asset,
    Document,
    SceneReference,
    Source,
    new_id,
    source_id,
)
from app.document.pipeline import AdventureBundle
from app.grid.grid_model import Grid
from app.image.image_loader import from_bytes
from app.project.project_io import load_project
from app.project.project_model import Project
from app.walls.wall_model import Wall

MAX_MANIFEST = 128_000_000
MAX_RESOURCE = 800_000_000
MAX_TOTAL = 2_000_000_000


def safe_resource(key):
    if not isinstance(key, str) or not key or "\\" in key or ":" in key or "\x00" in key:
        raise ValueError("项目资源路径无效。")
    path = PurePosixPath(key)
    if path.is_absolute() or any(p in ("", ".", "..") for p in key.split("/")):
        raise ValueError("项目资源路径不能越界。")
    return key


def save_adventure(bundle, path):
    bundle.graph.validate()
    resources = dict(bundle.resources)
    maps = {}
    for key, project in bundle.maps.items():
        project.validate()
        resource = f"maps/{sha256(key.encode()).hexdigest()}.{project.image.extension}"
        resources[resource] = project.image.data
        maps[key] = {"name": project.name, "image": resource, "imageMetadata": project.image.metadata,
                     "grid": project.grid.to_dict(), "walls": [w.to_dict() for w in project.walls.values()],
                     "metadata": project.metadata}
    manifest = {"projectVersion": 3, "adventure": bundle.graph.to_dict(), "maps": maps,
                "resources": {safe_resource(key): sha256(data).hexdigest() for key, data in resources.items()}}
    encoded = json.dumps(manifest, ensure_ascii=False, allow_nan=False).encode("utf-8")
    if len(encoded) > MAX_MANIFEST or sum(map(len, resources.values())) > MAX_TOTAL:
        raise ValueError("项目超过 V3 容器容量限制。")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w+b") as stream:
            with zipfile.ZipFile(stream, "w") as archive:
                archive.writestr("project.json", encoded, compress_type=zipfile.ZIP_DEFLATED)
                for key, data in resources.items():
                    if key == "project.json" or len(data) > MAX_RESOURCE:
                        raise ValueError("资源名称冲突或单资源超过容量限制。")
                    archive.writestr(key, data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def project_version(path):
    with zipfile.ZipFile(path) as archive:
        if archive.getinfo("project.json").file_size > MAX_MANIFEST:
            raise ValueError("项目清单过大。")
        return json.loads(archive.read("project.json")).get("projectVersion")


def load_adventure(path):
    if project_version(path) == 1:
        return migrate_map(load_project(path))
    with zipfile.ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) != len({e.filename for e in entries}) or sum(e.file_size for e in entries) > MAX_TOTAL + MAX_MANIFEST:
            raise ValueError("项目包含重复成员或解压大小超限。")
        manifest = json.loads(archive.read("project.json"))
        if manifest.get("projectVersion") != 3:
            raise ValueError("不支持的冒险项目版本。")
        graph = Adventure.from_dict(manifest["adventure"])
        resources = {}
        for key, digest in manifest["resources"].items():
            safe_resource(key)
            if key == "project.json" or archive.getinfo(key).file_size > MAX_RESOURCE:
                raise ValueError("资源大小或名称无效。")
            data = archive.read(key)
            if sha256(data).hexdigest() != digest:
                raise ValueError("项目资源校验失败。")
            resources[key] = data
    required = [d.resource for d in graph.documents if d.resource]
    required += [a.resource for a in graph.assets]
    required += [a.processed_resource for a in graph.assets if a.processed_resource]
    if any(key not in resources for key in required):
        raise ValueError("项目缺少引用的 PDF 或图像。")
    maps = {}
    for key, row in manifest.get("maps", {}).items():
        if not any(a.id == key for a in graph.assets):
            raise ValueError("地图未绑定素材。")
        walls = [Wall.from_dict(w) for w in row["walls"]]
        if len(walls) > 100_000 or len(walls) != len({w.id for w in walls}):
            raise ValueError("地图墙段重复或过多。")
        image = from_bytes(resources[row["image"]], row.get("imageMetadata", {}))
        project = Project(row["name"], image, Grid.from_dict(row["grid"]), {w.id: w for w in walls}, row.get("metadata", {}))
        project.validate()
        maps[key] = project
    return AdventureBundle(graph, resources, maps)


def migrate_map(project):
    """V1 and V2 both use version 1; keep geometry and analysis metadata unchanged."""
    project = deepcopy(project)
    digest = sha256(project.image.data).hexdigest()
    doc_id, asset_id = source_id("legacy-document", digest), source_id("legacy-asset", digest)
    resource = f"assets/{digest}.{project.image.extension}"
    source = Source(doc_id, project.name, 1, [0, 0, project.image.width, project.image.height])
    doc = Document(doc_id, project.name, digest, "", complete=True)
    asset = Asset(asset_id, project.name, [source], resource, project.image.width, project.image.height,
                  project.image.format, "legacy_map", digest, "battle_map", 1, ["从 V1/V2 项目迁移"], status="accepted")
    graph = Adventure(new_id(), project.name, [doc], assets=[asset], scenes=[SceneReference(new_id(), asset_id, project.name)])
    project.metadata.update({"adventure_id": graph.id, "asset_id": asset_id})
    return AdventureBundle(graph, {resource: project.image.data}, {asset_id: project})
