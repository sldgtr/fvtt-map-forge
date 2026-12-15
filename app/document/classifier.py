"""Replaceable local heuristic classifier. Confidence is a review score."""
import re
from typing import Protocol


class SemanticAnalyzer(Protocol):
    def classify_asset(self, asset, context): ...
    def identify_entities(self, sections): ...
    def score_relationship(self, source, target, context): ...
    def classify_section(self, section): ...


def nearby_blocks(asset, document):
    found = []
    for source in asset.sources:
        page = document.pages[source.page - 1]
        x0, y0, x1, y1 = source.bbox
        for block in page.blocks:
            if block.suppressed or block.kind == "image_label":
                continue
            bx0, by0, bx1, by1 = block.source.bbox
            overlap = max(0, min(x1, bx1) - max(x0, bx0))
            if overlap < min(x1 - x0, max(1, bx1 - bx0)) * .4:
                continue
            distance = min(abs(by0 - y1), abs(y0 - by1))
            if distance < 85:
                # Captions immediately below artwork outrank descriptive paragraphs.
                found.append((distance + (0 if by0 >= y1 else 15), block))
    return sorted(found, key=lambda row: row[0])


def classify_assets(assets, document):
    for asset in assets:
        if asset.status == "accepted":
            continue
        context = nearby_blocks(asset, document)
        short = [(d, b) for d, b in context if len(b.raw_text) < 120]
        caption = short[0][1].raw_text.strip() if short else ""
        asset.caption = caption
        evidence = []
        category, score = "unknown", .2
        if re.search(r"\b(world map|map of the world)\b|世界地图", caption, re.I):
            category, score = "world_map", .94
        elif re.search(r"\b(region(?:al)? map)\b|区域地图", caption, re.I):
            category, score = "regional_map", .92
        elif re.search(r"\bmap\b|地图|平面图", caption, re.I):
            category, score = "battle_map", .91
        elif re.search(r"\b(Captain|Lord|Lady|Sir|NPC|Portrait|Brother|Sister)\b|肖像|队长|爵士", caption, re.I):
            category, score = "npc_portrait", .87
        elif re.search(r"\b(dragon|goblin|beast|creature|wolf|monster)\b|怪物|生物", caption, re.I):
            category, score = "creature_art", .78
        elif re.search(r"\b(handout|letter|notice)\b|信件|告示|玩家手册", caption, re.I):
            category, score = "handout", .85
        elif re.search(r"\b(sword|amulet|artifact|item)\b|物品|宝剑", caption, re.I):
            category, score = "item_art", .75
        elif re.search(r"\b(view of|landscape|illustration of)\b|风景", caption, re.I):
            category, score = "location_art", .75
        elif len(asset.sources) >= 3 and max(asset.width, asset.height) < 600:
            category, score = "decorative", .8
            evidence.append("多页重复出现的小幅素材")
        if category != "unknown" and caption:
            evidence.extend([f"同列邻近文字：{caption}", "文字类别线索"])
            asset.name = re.sub(r"^(?:Map of|Portrait of)\s+", "", caption, flags=re.I).strip()
        else:
            evidence.append("图像尺寸或邻近文字不足以可靠分类，待人工审核")
        asset.category, asset.confidence, asset.evidence = category, score, evidence
