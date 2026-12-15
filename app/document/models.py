"""Version-neutral adventure graph and lossless PDF provenance."""
from dataclasses import asdict, dataclass, field, fields, is_dataclass
from math import isfinite
from typing import get_args, get_origin, get_type_hints
from uuid import NAMESPACE_URL, uuid4, uuid5


def new_id() -> str:
    return uuid4().hex


def source_id(*parts) -> str:
    return uuid5(NAMESPACE_URL, repr(parts)).hex


def decode(cls, data):
    """Strict typed JSON reconstruction; binary resources live outside manifests."""
    origin = get_origin(cls)
    if origin is list:
        return [decode(get_args(cls)[0], value) for value in data]
    if origin is dict:
        return {key: decode(get_args(cls)[1], value) for key, value in data.items()}
    if is_dataclass(cls):
        hints = get_type_hints(cls)
        return cls(**{f.name: decode(hints[f.name], data[f.name]) for f in fields(cls) if f.name in data})
    return data


@dataclass
class Source:
    document_id: str
    pdf: str
    page: int
    bbox: list[float]


@dataclass
class Span:
    text: str
    size: float
    font: str = ""
    bold: bool = False
    italic: bool = False


@dataclass
class Block:
    id: str
    source: Source
    raw_text: str
    spans: list[Span] = field(default_factory=list)
    kind: str = "paragraph"
    column: int = 0
    order: int = 0
    heading_level: int = 0
    suppressed: bool = False
    rows: list[list[str]] = field(default_factory=list)
    audience: str = "gm"


@dataclass
class Page:
    id: str
    source: Source
    width: float
    height: float
    blocks: list[Block] = field(default_factory=list)
    vectors: list[list[float]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@dataclass
class Document:
    id: str
    name: str
    sha256: str
    resource: str
    pages: list[Page] = field(default_factory=list)
    complete: bool = False


@dataclass
class Section:
    id: str
    name: str
    source: Source
    level: int = 0
    parent_id: str = ""
    block_ids: list[str] = field(default_factory=list)
    raw_text: str = ""
    kind: str = "unassigned"
    confidence: float = 0.5
    evidence: list[str] = field(default_factory=list)
    audience: str = "gm"


@dataclass
class Asset:
    id: str
    name: str
    sources: list[Source]
    resource: str
    width: int
    height: int
    format: str
    method: str
    sha256: str
    category: str = "unknown"
    confidence: float = 0.0
    evidence: list[str] = field(default_factory=list)
    caption: str = ""
    processed_resource: str = ""
    use_processed: bool = False
    status: str = "proposed"
    # PDF image matrix (a,b,c,d,e,f), per occurrence; used to invert native labels.
    transforms: list[list[float]] = field(default_factory=list)


@dataclass
class Entity:
    id: str
    name: str
    kind: str
    source: Source
    section_id: str = ""
    parent_id: str = ""
    number: str = ""
    description: str = ""
    aliases: list[str] = field(default_factory=list)
    mentions: list[Source] = field(default_factory=list)
    confidence: float = 0.5
    evidence: list[str] = field(default_factory=list)
    status: str = "proposed"


@dataclass
class Relationship:
    id: str
    from_id: str
    to_id: str
    kind: str
    confidence: float
    evidence: list[str] = field(default_factory=list)
    status: str = "proposed"


@dataclass
class Marker:
    id: str
    asset_id: str
    label: str
    x: float
    y: float
    source: Source
    confidence: float = 0.5
    evidence: list[str] = field(default_factory=list)


@dataclass
class JournalPage:
    id: str
    title: str
    source: Source
    section_id: str
    html: str
    audience: str = "gm"


@dataclass
class Journal:
    id: str
    title: str
    pages: list[JournalPage] = field(default_factory=list)
    status: str = "proposed"


@dataclass
class SceneReference:
    id: str
    asset_id: str
    name: str
    project_resource: str = ""
    journal_id: str = ""


@dataclass
class Adventure:
    id: str
    name: str
    documents: list[Document] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    assets: list[Asset] = field(default_factory=list)
    entities: list[Entity] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)
    markers: list[Marker] = field(default_factory=list)
    journals: list[Journal] = field(default_factory=list)
    scenes: list[SceneReference] = field(default_factory=list)
    analysis_version: int = 3
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data) -> "Adventure":
        result = decode(cls, data)
        result.validate()
        return result

    def validate(self) -> None:
        objects = [self, *self.documents, *self.sections, *self.assets, *self.entities,
                   *self.relationships, *self.markers, *self.journals, *self.scenes]
        for document in self.documents:
            for page in document.pages:
                objects.extend([page, *page.blocks])
        for journal in self.journals:
            objects.extend(journal.pages)
        ids = {item.id for item in objects}
        if len(ids) != len(objects) or any(not key for key in ids):
            raise ValueError("冒险数据包含重复或空 ID。")
        documents = {doc.id for doc in self.documents}
        assets = {asset.id: asset for asset in self.assets}
        for item in objects:
            if hasattr(item, "confidence") and (not isfinite(item.confidence) or not 0 <= item.confidence <= 1):
                raise ValueError("置信度须在 0–1 之间。")
            sources = getattr(item, "sources", []) + getattr(item, "mentions", [])
            if hasattr(item, "source"):
                sources = [*sources, item.source]
            for source in sources:
                if (source.document_id not in documents or source.page < 1 or len(source.bbox) != 4
                        or not all(isfinite(v) for v in source.bbox)
                        or source.bbox[2] < source.bbox[0] or source.bbox[3] < source.bbox[1]):
                    raise ValueError("来源页码或包围盒无效。")
        for relation in self.relationships:
            if relation.from_id not in ids or relation.to_id not in ids:
                raise ValueError("关系引用了不存在的对象。")
            if relation.status not in ("proposed", "accepted", "rejected"):
                raise ValueError("关系审核状态无效。")
        for collection in (self.sections, self.entities):
            parents = {obj.id: obj.parent_id for obj in collection}
            for key in parents:
                visited = {key}
                parent = parents[key]
                while parent:
                    if parent not in parents or parent in visited:
                        raise ValueError("结构父节点不存在或包含循环。")
                    visited.add(parent)
                    parent = parents[parent]
        section_ids = {s.id for s in self.sections}
        block_ids = {b.id for d in self.documents for p in d.pages for b in p.blocks}
        for section in self.sections:
            if any(key not in block_ids for key in section.block_ids):
                raise ValueError("段落引用了不存在的原文块。")
        for entity in self.entities:
            if entity.section_id and entity.section_id not in section_ids:
                raise ValueError("实体引用了不存在的段落。")
        for scene in self.scenes:
            if scene.asset_id not in assets:
                raise ValueError("场景引用了不存在的地图。")
        for journal in self.journals:
            if any(page.section_id not in section_ids for page in journal.pages):
                raise ValueError("Journal 页面引用了不存在的段落。")
        for marker in self.markers:
            asset = assets.get(marker.asset_id)
            if not asset or not (0 <= marker.x <= asset.width and 0 <= marker.y <= asset.height):
                raise ValueError("地图标记超出原图范围。")

    def search(self, query: str) -> list:
        needle = query.casefold().strip()
        return [obj for obj in [*self.sections, *self.entities, *self.assets, *self.markers]
                if needle in " ".join(str(getattr(obj, k, "")) for k in
                                      ("name", "raw_text", "description", "number", "caption", "label")).casefold()]
