"""Transactional adventure export; only the user-run import script writes to Foundry."""
import json
import re
import shutil
import tempfile
from copy import deepcopy
from html import escape
from pathlib import Path

from app.document.scenes import prepare_scene
from app.foundry.adapters import adapter_for, document_id, journal_data
from app.foundry.alignment import alignment_for
from app.foundry.exporter import _write_image, validate_asset_folder
from app.utils.paths import resource_path

FOLDERS = {"battle_map": "maps", "regional_map": "maps", "world_map": "maps", "npc_portrait": "portraits",
           "creature_art": "creatures", "location_art": "locations", "handout": "handouts", "item_art": "items",
           "decorative": "decorative", "unknown": "unknown"}


def safe_name(name):
    value = re.sub(r"[^\w\-]+", "-", name.casefold(), flags=re.UNICODE).strip("-_")[:70]
    return value or "asset"


def export_adventure(bundle, target: Path, folder: str, version=14):
    bundle.graph.validate()
    folder = validate_asset_folder(folder)
    adapter = adapter_for(version)
    target = target.resolve()
    if target.exists():
        raise FileExistsError("导出目录已存在，请使用新目录。")
    target.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(tempfile.mkdtemp(prefix=".mapforge-adventure-", dir=target.parent)).resolve()
    try:
        graph = bundle.graph
        assets, paths = [], {}
        for asset in graph.assets:
            key = asset.processed_resource if asset.use_processed and asset.processed_resource else asset.resource
            extension = Path(key).suffix.lower()
            relative = f"assets/{FOLDERS[asset.category]}/{safe_name(asset.name)}-{asset.id[:8]}{extension}"
            destination = stage / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(bundle.resources[key])
            paths[asset.id] = f"{folder}/{relative}"
            assets.append({"id": asset.id, "file": relative, "category": asset.category,
                           "exportPath": paths[asset.id], "processed": key != asset.resource})
        journals = []
        entities = {e.id: e for e in graph.entities}
        for journal in graph.journals:
            if journal.status != "accepted":
                continue
            copy = deepcopy(journal)
            for page in copy.pages:
                for relation in graph.relationships:
                    entity = entities.get(relation.from_id)
                    if (relation.status == "accepted" and relation.kind in ("portrait_of", "map_of", "illustrates")
                            and entity and entity.section_id == page.section_id and relation.to_id in paths):
                        page.html += f'<p><img src="{escape(paths[relation.to_id], quote=True)}" alt="{escape(entity.name, quote=True)}"></p>'
            journals.append(journal_data(copy, version))
        scenes = []
        transforms = {}
        for reference in graph.scenes:
            if reference.asset_id not in bundle.maps:
                continue
            model = prepare_scene(bundle, reference.asset_id)
            alignment = alignment_for(model)
            relative = f"assets/maps/{safe_name(reference.name)}-{reference.id[:8]}"
            directory = stage / relative
            directory.mkdir(parents=True)
            filename = _write_image(model, alignment, directory, False, 94)
            data = adapter.convert(model, alignment, f"{folder}/{relative}/{filename}")
            data["_id"] = document_id(reference.id)
            scenes.append(data)
            transforms[reference.id] = alignment.to_dict()
        payload = {"format": "fvtt-map-forge-adventure", "version": 3, "targetFoundry": version,
                   "name": graph.name, "journals": journals, "scenes": scenes, "assets": assets}
        def write(name, data):
            (stage / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
        write("adventure.json", payload)
        write("source-graph.json", graph.to_dict())
        write("transforms.json", transforms)
        (stage / "import-adventure.js").write_bytes(resource_path("resources/import-adventure.js").read_bytes())
        (stage / "导入说明.txt").write_text(
            f"FVTT Map Forge V3 · Foundry {version}\n\n"
            f"1. 将本包 assets 目录整体复制/上传到 User Data/{folder}/assets。保持目录层级。\n"
            "2. 备份目标世界；在 Foundry 中以 GM 打开一个脚本宏，将 import-adventure.js 粘贴为宏内容。\n"
            "3. 用户主动运行宏，选择 adventure.json；核对数量并确认创建。宏先检查版本、结构与 ID 冲突。\n"
            "4. 宏按原 ID 创建 Journals 再创建 Scenes，保持地图钉和页面引用；不会覆盖已有文档。\n"
            "5. 打开地图，检查背景、网格、墙门以及房间标记能否打开对应 Journal 页面。\n\n"
            "应用本身不会连接或修改 Foundry 世界。不要分别使用右键 Import Data 创建空 Journal 后导入，"
            "该流程可能改变顶层 ID，破坏跨文档引用。需要重复导入时先在测试世界处理已有对象。\n"
            "仅导出已接受的 Journal 和关系；未知素材仍保留在 assets/unknown，全部来源结构在 source-graph.json。\n"
            "Journal 默认 GM-only，框文也不会自动开放给玩家。请由 GM 核对后设置权限。\n"
            "已核对官方 v13/v14 API 并进行本地坐标/引用测试；尚未在实际 Foundry 世界验证导入。\n",
            encoding="utf-8-sig")
        stage.rename(target)
    finally:
        if stage.exists():
            if stage.parent != target.parent or not stage.name.startswith(".mapforge-adventure-"):
                raise RuntimeError("Unsafe temporary export path")
            shutil.rmtree(stage)
    return target
