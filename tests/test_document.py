import pytest
from document_fixture import make_adventure

from app.document.assets import extract_assets
from app.document.classifier import classify_assets
from app.document.entities import detect_areas, detect_entities
from app.document.journals import build_journals
from app.document.markers import (
    detect_native_markers,
    inverse_image_point,
    link_markers,
)
from app.document.models import (
    Adventure,
    Document,
    Entity,
    Relationship,
    Source,
    source_id,
)
from app.document.parser import parse_pdf
from app.document.pipeline import AdventureBundle
from app.document.relationships import (
    link_maps,
    link_portraits,
    merge_entities,
    resolve_entities,
)
from app.document.scenes import prepare_scene
from app.document.structure import build_sections


def test_stable_ids_and_source_roundtrip():
    source = Source("doc", "模组.pdf", 2, [10, 20, 30, 40])
    graph = Adventure("adv", "Test", documents=[Document("doc", "模组.pdf", "sha", "documents/a.pdf")],
                      entities=[Entity("a", "Same", "npc", source), Entity("b", "Same", "npc", source)],
                      relationships=[Relationship("r", "a", "b", "possible_duplicate", .5)])
    assert Adventure.from_dict(graph.to_dict()) == graph
    assert source_id("doc", 2, 1) == source_id("doc", 2, 1)
    graph.entities[0].name = "Renamed"
    assert graph.relationships[0].from_id == "a"
    assert graph.search("renamed")[0].id == "a"
    graph.relationships[0].to_id = "missing"
    with pytest.raises(ValueError):
        graph.validate()


def test_layout_reading_order_tables_and_raw_text(tmp_path):
    doc = parse_pdf(make_adventure(tmp_path / "adventure.pdf"))
    assert doc.complete and len(doc.pages) == 4
    blocks = sorted(doc.pages[1].blocks, key=lambda b: b.order)
    texts = [b.raw_text for b in blocks if not b.suppressed]
    assert texts.index("2. Guard Room") < texts.index("Captain Varro")
    assert any(b.kind == "boxed_text" for b in blocks)
    assert any(b.kind == "table" and b.rows[1] == ["1", "Wolves"] for b in doc.pages[2].blocks)
    assert any(b.raw_text == "The Blackstone Adventure" and b.suppressed for b in blocks)
    assert doc.pages[3].warnings


def test_sections_keep_original_text_and_area_styles(tmp_path):
    doc = parse_pdf(make_adventure(tmp_path / "adventure.pdf"))
    sections = build_sections(doc)
    by_name = {s.name: s for s in sections}
    assert by_name["Blackstone Keep"].parent_id == by_name["Chapter 1: Borderlands"].id
    assert by_name["A1. Entrance Hall"].parent_id == by_name["Blackstone Keep"].id
    assert "The iron gate stands open." in by_name["A1. Entrance Hall"].raw_text
    assert {s.name for s in sections if s.kind == "area"} == {"A1. Entrance Hall", "2. Guard Room", "Area 4: Laboratory"}


def test_original_assets_and_occurrences(tmp_path):
    import pymupdf
    path = make_adventure(tmp_path / "adventure.pdf")
    doc = parse_pdf(path)
    assets, resources = extract_assets(path, doc)
    assert len(assets) == 3
    assert (assets[0].width, assets[0].height) == (800, 600)
    with pymupdf.open(path) as pdf:
        assert resources[assets[0].resource] == pdf.extract_image(pdf[0].get_images()[0][0])["image"]
        page = pdf.new_page()
        page.insert_image(pymupdf.Rect(0, 0, 100, 75), stream=resources[assets[0].resource])
        pdf.save(tmp_path / "repeated.pdf")
    repeated = tmp_path / "repeated.pdf"
    assets2, _ = extract_assets(repeated, parse_pdf(repeated))
    assert len(assets2) == 3 and len(assets2[0].sources) == 2


def test_caption_classification_does_not_guess_scanned_page(tmp_path):
    path = make_adventure(tmp_path / "adventure.pdf")
    doc = parse_pdf(path)
    assets, _ = extract_assets(path, doc)
    classify_assets(assets, doc)
    assert [a.category for a in assets] == ["battle_map", "npc_portrait", "unknown"]
    assert assets[0].name == "Blackstone Keep"
    assert assets[1].confidence > .8 and assets[1].evidence


def test_named_entities(tmp_path):
    sections = build_sections(parse_pdf(make_adventure(tmp_path / "adventure.pdf")))
    entities = detect_entities(sections)
    assert [(e.name, e.kind) for e in entities if e.kind != "chapter"] == [
        ("Blackstone Keep", "location"), ("Captain Varro", "npc")]


def test_numbered_area_parent_and_source(tmp_path):
    sections = build_sections(parse_pdf(make_adventure(tmp_path / "adventure.pdf")))
    entities = detect_areas(sections, detect_entities(sections))
    keep = next(e for e in entities if e.name == "Blackstone Keep")
    areas = [e for e in entities if e.kind == "area"]
    assert [e.number for e in areas] == ["A1", "2", "4"]
    assert all(e.parent_id == keep.id and e.source.page == 2 for e in areas)
    assert areas[0].name == "Entrance Hall"
    assert "The iron gate stands open." in areas[0].description


def test_resolution_is_scoped_and_merge_can_be_reversed():
    src = Source("doc", "x.pdf", 1, [0, 0, 10, 10])
    graph = Adventure("adv", "Test", documents=[Document("doc", "x.pdf", "sha", "doc.pdf")], entities=[
        Entity("a", "Varro", "npc", src), Entity("b", "Varro", "npc", src),
        Entity("c", "Captain Varro", "npc", src), Entity("d", "Varro", "npc", src, parent_id="c")])
    resolve_entities(graph)
    assert [e.id for e in graph.entities] == ["a", "c", "d"]
    assert any(r.kind == "possible_duplicate" for r in graph.relationships)
    before = merge_entities(graph, "a", "c")
    assert next(e for e in graph.entities if e.id == "d").parent_id == "a"
    assert len(before.entities) == 3
    graph.validate()


def fixture_graph(tmp_path):
    path = make_adventure(tmp_path / "adventure.pdf")
    doc = parse_pdf(path)
    sections = build_sections(doc)
    assets, resources = extract_assets(path, doc)
    classify_assets(assets, doc)
    graph = Adventure("adv", "Blackstone Adventure", documents=[doc], sections=sections, assets=assets,
                      entities=detect_areas(sections, detect_entities(sections)))
    return graph, resources


def test_portrait_link_uses_name_and_page(tmp_path):
    graph, _ = fixture_graph(tmp_path)
    link_portraits(graph)
    assert len(graph.relationships) == 1
    link = graph.relationships[0]
    assert link.kind == "portrait_of" and link.status == "proposed" and link.confidence >= .9
    assert next(e for e in graph.entities if e.id == link.from_id).name == "Captain Varro"
    graph.assets[1].caption = "Unrelated character"
    graph.relationships.clear()
    link_portraits(graph)
    assert not graph.relationships


def test_map_link_is_stable_on_rerun(tmp_path):
    graph, _ = fixture_graph(tmp_path)
    link_maps(graph)
    assert len(graph.relationships) == 1
    link = graph.relationships[0]
    assert link.kind == "map_of" and link.confidence >= .9
    assert next(e for e in graph.entities if e.id == link.from_id).name == "Blackstone Keep"
    link.status = "rejected"
    link_maps(graph)
    assert len(graph.relationships) == 1 and graph.relationships[0].status == "rejected"


def test_native_map_labels_and_scoped_area_links(tmp_path):
    graph, _ = fixture_graph(tmp_path)
    link_maps(graph)
    detect_native_markers(graph)
    link_markers(graph)
    assert {m.label for m in graph.markers} == {"A1", "2"}
    assert len([r for r in graph.relationships if r.kind == "area_marker"]) == 2
    assert 240 < next(m.x for m in graph.markers if m.label == "A1") < 280
    assert inverse_image_point([0, 100, -200, 0, 200, 0], 150, 25, 800, 600) == (200, 150)
    graph.validate()


def test_journal_semantics_source_and_reviewed_edits(tmp_path):
    graph, _ = fixture_graph(tmp_path)
    original = graph.sections[1].raw_text
    journals = build_journals(graph)
    keep = next(j for j in journals if j.title == "Blackstone Keep")
    assert len(keep.pages) >= 4
    html = "\n".join(p.html for j in journals for p in j.pages)
    assert "<table>" in html and "<blockquote" in html and "<strong>" in html
    assert "The Blackstone Adventure" not in html
    keep.status = "accepted"
    keep.pages[0].html = "<p>Reviewed edit</p>"
    build_journals(graph)
    assert next(j for j in graph.journals if j.id == keep.id).pages[0].html == "<p>Reviewed edit</p>"
    assert graph.sections[1].raw_text == original
    graph.validate()


def test_scene_notes_review_gate_and_crop_coordinates(tmp_path):
    from app.image.image_loader import from_bytes
    from app.image.image_utils import crop_geometry
    from app.project.project_model import Project
    graph, resources = fixture_graph(tmp_path)
    link_maps(graph)
    detect_native_markers(graph)
    link_markers(graph)
    build_journals(graph)
    asset = graph.assets[0]
    project = Project(asset.name, from_bytes(resources[asset.resource]))
    bundle = AdventureBundle(graph, resources, {asset.id: project})
    assert not prepare_scene(bundle, asset.id).notes
    for r in graph.relationships:
        r.status = "accepted"
    for j in graph.journals:
        j.status = "accepted"
    scene = prepare_scene(bundle, asset.id)
    assert len(scene.notes) == 2 and scene.journal_id
    original = scene.notes[0]
    project.image, project.grid, project.walls = crop_geometry(project, (100, 100, 800, 600))
    cropped = prepare_scene(bundle, asset.id)
    assert cropped.notes[0].x == original.x - 100
    assert cropped.notes[0].y == original.y - 100


@pytest.mark.parametrize("version", [13, 14])
def test_adventure_export_ids_notes_and_assets(tmp_path, version):
    import json

    from app.document.models import SceneReference
    from app.foundry.adventure_exporter import export_adventure
    from app.image.image_loader import from_bytes
    from app.project.project_model import Project
    graph, resources = fixture_graph(tmp_path)
    link_maps(graph)
    detect_native_markers(graph)
    link_markers(graph)
    build_journals(graph)
    for r in graph.relationships:
        r.status = "accepted"
    for j in graph.journals:
        j.status = "accepted"
    asset = graph.assets[0]
    graph.scenes.append(SceneReference("scene", asset.id, "Keep"))
    bundle = AdventureBundle(graph, resources, {asset.id: Project("Keep", from_bytes(resources[asset.resource]))})
    target = export_adventure(bundle, tmp_path / f"export{version}", "uploads/adventure", version)
    data = json.loads((target / "adventure.json").read_text(encoding="utf-8"))
    scene = data["scenes"][0]
    assert len(scene["notes"]) == 2
    for note in scene["notes"]:
        journal = next(j for j in data["journals"] if j["_id"] == note["entryId"])
        assert any(p["_id"] == note["pageId"] for p in journal["pages"])
        if version == 14:
            assert note["levels"] == [scene["initialLevel"]]
        else:
            assert "levels" not in note
    assert all((target / row["file"]).exists() for row in data["assets"])
    assert all(j["ownership"]["default"] == 0 for j in data["journals"])
    assert graph.journals[0].pages[0].html.find("uploads/adventure") < 0


def test_v3_portable_roundtrip_and_legacy_migration(tmp_path):
    from app.document.pipeline import analyze_adventure
    from app.document.storage import load_adventure, save_adventure
    from app.image.image_loader import from_bytes
    from app.project.project_io import save_project
    from app.project.project_model import Project
    bundle = analyze_adventure(make_adventure(tmp_path / "adventure.pdf"))
    bundle.graph.relationships[0].status = "rejected"
    path = tmp_path / "portable.fvttmap"
    save_adventure(bundle, path)
    assert load_adventure(path) == bundle
    asset = bundle.graph.assets[0]
    project = Project("Old map", from_bytes(bundle.resources[asset.resource]), metadata={"analysis": {"candidates": []}})
    save_project(project, tmp_path / "old.fvttmap")
    migrated = load_adventure(tmp_path / "old.fvttmap")
    assert len(migrated.maps) == 1
    assert next(iter(migrated.maps.values())).metadata["analysis"] == project.metadata["analysis"]
    save_adventure(migrated, tmp_path / "migrated.fvttmap")
    loaded = load_adventure(tmp_path / "migrated.fvttmap")
    assert loaded.graph == migrated.graph
    assert next(iter(loaded.maps.values())).image.data == project.image.data


def test_cache_cancel_resume_and_invalidation(tmp_path):
    from threading import Event

    from app.analysis.models import Cancelled
    from app.document.cache import AnalysisCache
    from app.document.pipeline import analyze_adventure
    path = make_adventure(tmp_path / "adventure.pdf")
    cancel = Event()
    def progress(text, value):
        if "2/4" in text:
            cancel.set()
    with pytest.raises(Cancelled):
        analyze_adventure(path, cancel=cancel, progress=progress, cache_root=tmp_path / "cache")
    assert len(list((tmp_path / "cache").rglob("page-*.json"))) == 2
    messages = []
    bundle = analyze_adventure(path, progress=lambda text, value: messages.append(text), cache_root=tmp_path / "cache")
    assert any("复用页面缓存" in message for message in messages)
    cached = analyze_adventure(path, cache_root=tmp_path / "cache")
    assert cached.graph == bundle.graph
    assert AnalysisCache(tmp_path / "cache", "a").directory != AnalysisCache(tmp_path / "cache", "b").directory
    assert AnalysisCache(tmp_path / "cache", "a", {"ocr": True}).directory != AnalysisCache(tmp_path / "cache", "a").directory
