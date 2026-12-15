"""V3 checks runnable inside the frozen executable without test dependencies."""
import json

from app.document.fixtures import make_adventure
from app.document.journals import build_journals
from app.document.models import SceneReference, new_id
from app.document.pipeline import analyze_adventure
from app.document.storage import load_adventure, save_adventure
from app.foundry.adventure_exporter import export_adventure
from app.image.image_loader import from_bytes
from app.project.project_model import Project


def run_v3_checks(root, checks):
    path = make_adventure(root / "blackstone-adventure.pdf")
    bundle = analyze_adventure(path, cache_root=root / "cache")
    graph = bundle.graph
    assert len(graph.documents[0].pages) == 4
    assert {e.number for e in graph.entities if e.kind == "area"} == {"A1", "2", "4"}
    assert len(graph.assets) == 3 and len(graph.markers) == 2
    assert {r.kind for r in graph.relationships} == {"map_of", "portrait_of", "area_marker"}
    checks.append("V3 native PDF layout, sections, assets, entities and scoped map markers")
    build_journals(graph)
    for journal in graph.journals:
        journal.status = "accepted"
    for relation in graph.relationships:
        relation.status = "accepted"
    asset = graph.assets[0]
    graph.scenes.append(SceneReference(new_id(), asset.id, "Blackstone Keep"))
    bundle.maps[asset.id] = Project(asset.name, from_bytes(bundle.resources[asset.resource]))
    project_path = root / "adventure.fvttmap"
    save_adventure(bundle, project_path)
    restored = load_adventure(project_path)
    assert restored.graph == graph and restored.maps == bundle.maps
    assert restored.resources[graph.documents[0].resource] == path.read_bytes()
    checks.append("V3 portable original PDF, artwork, graph, journals and map roundtrip")
    for version in (13, 14):
        target = export_adventure(restored, root / f"adventure-v{version}", "uploads/selftest", version)
        payload = json.loads((target / "adventure.json").read_text(encoding="utf-8"))
        assert len(payload["scenes"][0]["notes"]) == 2
        for note in payload["scenes"][0]["notes"]:
            journal = next(j for j in payload["journals"] if j["_id"] == note["entryId"])
            assert any(p["_id"] == note["pageId"] for p in journal["pages"])
        checks.append(f"V3 Foundry {version} Scene-Journal-Note ID resolution and assets")
    cached = analyze_adventure(path, cache_root=root / "cache")
    assert cached.graph.relationships[0].status == "proposed"
    checks.append("V3 versioned local analysis cache isolated from reviewed project edits")
