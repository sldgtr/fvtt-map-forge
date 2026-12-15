"""Bind reviewed adventure graph relationships to existing map SceneModels."""
from dataclasses import replace

from app.foundry.scene_model import SceneModel, SceneNote


def prepare_scene(bundle, asset_id):
    graph = bundle.graph
    project = bundle.maps[asset_id]
    model = SceneModel.from_project(project)
    pages = {p.section_id: (j.id, p.id) for j in graph.journals if j.status == "accepted" for p in j.pages}
    entities = {e.id: e for e in graph.entities}
    markers = {m.id: m for m in graph.markers if m.asset_id == asset_id}
    relations = [r for r in graph.relationships if r.status == "accepted"]
    locations = [entities[r.from_id] for r in relations if r.kind == "map_of" and r.to_id == asset_id
                 and r.from_id in entities and entities[r.from_id].kind == "location"]
    journal_ids = {pages[e.section_id][0] for e in locations if e.section_id in pages}
    journal = next(iter(journal_ids)) if len(journal_ids) == 1 else ""
    notes = []
    left = sum(box[0] for box in project.image.metadata.get("crops", []))
    top = sum(box[1] for box in project.image.metadata.get("crops", []))
    used = set()
    for relation in relations:
        if relation.kind != "area_marker" or relation.from_id not in markers or relation.to_id not in entities:
            continue
        marker, area = markers[relation.from_id], entities[relation.to_id]
        if area.section_id not in pages:
            continue
        if marker.id in used:
            raise ValueError(f"标记 {marker.label} 有多个已接受的区域关系，请先修正。")
        used.add(marker.id)
        x, y = marker.x - left, marker.y - top
        if 0 <= x <= project.image.width and 0 <= y <= project.image.height:
            jid, pid = pages[area.section_id]
            notes.append(SceneNote(marker.id, f"{area.number}. {area.name}", x, y, jid, pid))
    return replace(model, notes=tuple(notes), journal_id=journal)
