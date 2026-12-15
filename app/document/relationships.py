"""Graph edits and conservative linking; proposals require explicit acceptance."""
from copy import deepcopy

from app.document.models import Relationship, source_id


def propose(graph, from_id, to_id, kind, confidence, evidence):
    key = source_id(from_id, to_id, kind)
    existing = next((r for r in graph.relationships if r.id == key), None)
    if existing:
        return existing
    result = Relationship(key, from_id, to_id, kind, confidence, evidence)
    graph.relationships.append(result)
    return result


def resolve_entities(graph):
    """Only exact names in the same scope merge automatically; aliases are proposals."""
    seen = {}
    for entity in list(graph.entities):
        key = (entity.kind, entity.name.strip().casefold(), entity.parent_id, entity.number)
        if key in seen:
            merge_entities(graph, seen[key], entity.id)
        else:
            seen[key] = entity.id
    for index, first in enumerate(graph.entities):
        if first.kind not in ("npc", "location"):
            continue
        for second in graph.entities[index + 1:]:
            if first.kind != second.kind:
                continue
            a, b = first.name.casefold().split(), second.name.casefold().split()
            if a == b or set(a) < set(b) or set(b) < set(a):
                propose(graph, first.id, second.id, "possible_duplicate", .55,
                        ["同名或部分名字相同；未自动合并跨地点/短别名"])


def manual_relationship(graph, first, second, kind):
    """Normalize selection direction and reject structurally unusable links."""
    entities = {e.id: e for e in graph.entities}
    assets = {a.id for a in graph.assets}
    markers = {m.id for m in graph.markers}
    if kind in ("map_of", "portrait_of", "illustrates"):
        if first in assets:
            first, second = second, first
        expected = "location" if kind == "map_of" else "npc" if kind == "portrait_of" else None
        if first not in entities or second not in assets or (expected and entities[first].kind != expected):
            raise ValueError("地图关联需要地点与素材；肖像关联需要 NPC 与素材。")
    elif kind == "area_marker":
        if second in markers:
            first, second = second, first
        if first not in markers or second not in entities or entities[second].kind != "area":
            raise ValueError("标记关联需要地图标记与区域实体。")
    elif kind == "located_in":
        if first not in entities or second not in entities or entities[second].kind not in ("location", "area"):
            raise ValueError("所在位置必须是地点或区域实体。")
    result = propose(graph, first, second, kind, 1, ["人工指定"])
    result.status = "accepted"
    return result


def merge_entities(graph, keep_id, remove_id):
    """Returns a full pre-edit snapshot for undo/unmerge by the UI."""
    if keep_id == remove_id:
        raise ValueError("请选择两个不同实体。")
    by_id = {e.id: e for e in graph.entities}
    keep, remove = by_id[keep_id], by_id[remove_id]
    if keep.kind != remove.kind:
        raise ValueError("只能合并同类型实体。")
    ancestor = keep
    while ancestor.parent_id in by_id:
        if ancestor.parent_id == remove_id:
            raise ValueError("不能把父实体合并进其子实体。")
        ancestor = by_id[ancestor.parent_id]
    before = deepcopy(graph)
    keep.aliases = sorted(set([*keep.aliases, *remove.aliases, remove.name]) - {keep.name})
    keep.mentions.extend([remove.source, *remove.mentions])
    if remove.description and remove.description != keep.description:
        keep.description += "\n\n" + remove.description
    for entity in graph.entities:
        if entity.parent_id == remove_id:
            entity.parent_id = keep_id
    for relation in graph.relationships:
        if relation.from_id == remove_id:
            relation.from_id = keep_id
        if relation.to_id == remove_id:
            relation.to_id = keep_id
    graph.relationships = [r for r in graph.relationships if r.from_id != r.to_id]
    graph.entities = [e for e in graph.entities if e.id != remove_id]
    return before


def link_portraits(graph):
    for asset in graph.assets:
        if asset.category not in ("npc_portrait", "creature_art", "unknown"):
            continue
        for entity in graph.entities:
            if entity.kind not in ("npc", "creature"):
                continue
            name_match = entity.name.casefold() in asset.caption.casefold()
            same_page = any(s.page == entity.source.page and s.document_id == entity.source.document_id for s in asset.sources)
            if name_match:
                propose(graph, entity.id, asset.id, "portrait_of", .95 if same_page else .8,
                        [f"图注包含名字：{entity.name}", "同页" if same_page else "跨页名字匹配，需核对"])


def link_maps(graph):
    for asset in graph.assets:
        if asset.category not in ("battle_map", "regional_map", "world_map"):
            continue
        for entity in graph.entities:
            if entity.kind != "location":
                continue
            if entity.name.casefold() in asset.caption.casefold():
                same_page = any(s.page == entity.source.page and s.document_id == entity.source.document_id for s in asset.sources)
                propose(graph, entity.id, asset.id, "map_of", .96 if same_page else .84,
                        [f"地图图注包含地点：{entity.name}", "同页" if same_page else "跨页具名匹配"])


def review_queue(graph):
    queue = [(1 - r.confidence, "relationship", r.id, r.kind) for r in graph.relationships if r.status == "proposed"]
    linked = {r.to_id for r in graph.relationships if r.status != "rejected"}
    for asset in graph.assets:
        if asset.id not in linked or asset.category == "unknown":
            queue.append((1.2 if "map" in asset.category else .9, "asset", asset.id, "未关联 / 未分类"))
    linked_markers = {r.from_id for r in graph.relationships if r.kind == "area_marker" and r.status != "rejected"}
    queue.extend((1.1, "marker", m.id, "未匹配区域") for m in graph.markers if m.id not in linked_markers)
    return sorted(queue, reverse=True)
