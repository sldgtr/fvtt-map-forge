"""Manual structural corrections for the adventure review window."""
from PySide6.QtWidgets import QInputDialog

from app.document.models import Entity, new_id


def correct_structure(window):
    obj = window.objects().get(window.current_id)
    if not obj:
        return
    actions = ["从本段建立实体", "更改实体类型", "更改所属地点", "修改区域编号", "修改文字用途", "修改标记坐标", "删除标记"]
    action, ok = QInputDialog.getItem(window, "修正结构", "修正当前对象", actions, 0, False)
    if not ok:
        return
    entities = {e.id: e for e in window.bundle.graph.entities}
    if action == "从本段建立实体" and hasattr(obj, "block_ids"):
        kind, ok = QInputDialog.getItem(window, "实体类型", "类型", ["location", "npc", "area", "creature"], 0, False)
        if ok:
            window.edit("建立实体", lambda graph: graph.entities.append(Entity(new_id(), obj.name, kind, obj.source,
                        obj.id, description=obj.raw_text, confidence=1, evidence=["人工建立"], status="accepted")))
    elif action == "更改实体类型" and obj.id in entities:
        kind, ok = QInputDialog.getItem(window, "实体类型", "类型", ["location", "npc", "area", "creature", "chapter"], 0, False)
        if ok:
            window.edit("修改实体类型", lambda graph: setattr(next(e for e in graph.entities if e.id == obj.id), "kind", kind))
    elif action == "更改所属地点" and obj.id in entities:
        locations = [e for e in entities.values() if e.kind == "location" and e.id != obj.id]
        labels = ["未分配"] + [f"{e.name} · {e.id[:8]}" for e in locations]
        value, ok = QInputDialog.getItem(window, "所属地点", "选择地点", labels, 0, False)
        if ok:
            parent = locations[labels.index(value)-1].id if value != "未分配" else ""
            window.edit("修改所属地点", lambda graph: setattr(next(e for e in graph.entities if e.id == obj.id), "parent_id", parent))
    elif action == "修改区域编号" and obj.id in entities:
        value, ok = QInputDialog.getText(window, "区域编号", "编号", text=obj.number)
        if ok:
            window.edit("修改区域编号", lambda graph: setattr(next(e for e in graph.entities if e.id == obj.id), "number", value.strip()))
    elif action == "修改文字用途" and hasattr(obj, "block_ids"):
        value, ok = QInputDialog.getItem(window, "文字用途", "用途（默认仍仅 GM 可见）", ["gm", "player", "handout"], 0, False)
        if ok:
            def change(graph):
                section = next(s for s in graph.sections if s.id == obj.id)
                section.audience = value
                for doc in graph.documents:
                    for page in doc.pages:
                        for block in page.blocks:
                            if block.id in section.block_ids:
                                block.audience = value
            window.edit("修改文字用途", change)
    elif action == "修改标记坐标" and hasattr(obj, "asset_id"):
        value, ok = QInputDialog.getText(window, "原图像素坐标", "X, Y", text=f"{obj.x}, {obj.y}")
        if ok:
            def change(graph):
                marker = next(m for m in graph.markers if m.id == obj.id)
                marker.x, marker.y = map(float, value.split(","))
            window.edit("移动地图标记", change)
    elif action == "删除标记" and hasattr(obj, "asset_id"):
        def change(graph):
            graph.markers = [m for m in graph.markers if m.id != obj.id]
            graph.relationships = [r for r in graph.relationships if obj.id not in (r.from_id, r.to_id)]
        window.edit("删除地图标记", change)
    else:
        window.status.setText("当前对象不适用此操作，请选择相应实体、段落或标记。")
