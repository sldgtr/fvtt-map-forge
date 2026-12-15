"""Explicit local analysis stages, independent of Qt."""
from dataclasses import dataclass, field

from app.analysis.models import checkpoint
from app.document.assets import extract_assets
from app.document.classifier import classify_assets
from app.document.entities import detect_areas, detect_entities
from app.document.markers import detect_native_markers, link_markers
from app.document.models import Adventure, source_id
from app.document.parser import parse_pdf
from app.document.relationships import link_maps, link_portraits, resolve_entities
from app.document.structure import build_sections
from app.project.project_model import Project


@dataclass
class AdventureBundle:
    graph: Adventure
    resources: dict[str, bytes] = field(default_factory=dict)
    maps: dict[str, Project] = field(default_factory=dict)


def analyze_adventure(path, password="", cancel=None, progress=None, cache_root=None):
    progress = progress or (lambda text, value: None)
    cache = None
    if cache_root:
        from hashlib import sha256

        from app.document.cache import AnalysisCache

        # Authenticate even if an earlier authorized analysis populated the cache.
        from app.pdf.extractor import open_document
        with open_document(path, password):
            pass
        cache = AnalysisCache(cache_root, sha256(path.read_bytes()).hexdigest())
        checkpoint(cancel)
        completed = cache.completed()
        if completed:
            progress("已复用文档布局、素材和关系缓存", 100)
            return completed
    document = parse_pdf(path, password, cancel, progress,
                         page_callback=cache.put_page if cache else None,
                         cached_pages=cache.pages() if cache else None)
    checkpoint(cancel)
    sections = build_sections(document)
    assets, resources = extract_assets(path, document, password, cancel, progress)
    resources[document.resource] = path.read_bytes()
    graph = Adventure(source_id(document.id, "adventure"), path.stem, [document], sections, assets)
    progress("识别地点、人物与区域", 65)
    graph.entities = detect_areas(sections, detect_entities(sections))
    checkpoint(cancel)
    resolve_entities(graph)
    classify_assets(assets, document)
    progress("建立地图、肖像与区域关系", 80)
    link_portraits(graph)
    link_maps(graph)
    detect_native_markers(graph)
    link_markers(graph)
    graph.warnings = [f"p{p.source.page}: {w}" for p in document.pages for w in p.warnings]
    graph.validate()
    progress(f"完成 · {len(assets)} 素材 · {len(graph.entities)} 实体 · {len(graph.relationships)} 关系", 100)
    bundle = AdventureBundle(graph, resources)
    if cache:
        cache.put_completed(bundle)
    return bundle
