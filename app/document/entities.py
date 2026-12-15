"""Conservative named entity candidates from structural and lexical evidence."""
import re

from app.document.models import Entity, source_id
from app.document.structure import AREA_PATTERN

PERSON = re.compile(r"\b(?:Captain|Lord|Lady|Sir|Brother|Sister|King|Queen|Doctor|Master)[ \t]+[A-Z][\w'-]+(?:[ \t]+[A-Z][\w'-]+)?|[\u4e00-\u9fff]{2,8}(?:队长|爵士|领主|国王)")
LOCATION = re.compile(r"\b(?:keep|castle|town|village|dungeon|temple|tower|forest|valley|city|fort|shrine|cavern)\b|城堡|城镇|村庄|地城|神殿|要塞", re.I)
INTRODUCTION = re.compile(r"\b(?:he|she|his|her|human|dwarf|elf|merchant|guard|wizard|priest|warrior|villager)\b|他|她|商人|法师|牧师", re.I)
NAMED_AREA = re.compile(r"\b(?:hall|room|chamber|entrance|laboratory|kitchen|cellar|courtyard)\b|大厅|房间|入口|庭院|实验室", re.I)


def detect_entities(sections):
    entities = []
    children = {s.parent_id for s in sections if s.kind == "area"}
    section_entities = {}
    for section in sections:
        if section.kind in ("area", "unassigned"):
            continue
        person = PERSON.fullmatch(section.name) or (section.level >= 3 and len(section.name.split()) in (2, 3)
                 and section.name.istitle() and INTRODUCTION.search(section.raw_text[len(section.name):]))
        kind = "chapter" if section.kind == "chapter" else "npc" if person else "location" if (
            section.id in children or LOCATION.search(section.name)) else ""
        if not kind:
            continue
        parent_id = section_entities.get(section.parent_id, "")
        entity = Entity(source_id(section.id, "entity"), section.name, kind, section.source,
                        section.id, parent_id, description=section.raw_text,
                        confidence=.9 if person or section.id in children else .75,
                        evidence=["章节结构", "人物称谓" if person else "区域子标题" if section.id in children else "地点/章节词汇"])
        entities.append(entity)
        section_entities[section.id] = entity.id
    # Explicit introductions in body text, scoped to the nearest section entity.
    seen = {(e.name.casefold(), e.parent_id) for e in entities}
    for section in sections:
        for match in PERSON.finditer(section.raw_text):
            name = match.group().strip()
            if any(e.kind == "npc" and e.name.casefold() == name.casefold()
                   and (e.section_id == section.id or e.source.page == section.source.page) for e in entities):
                continue
            parent = section_entities.get(section.id, section_entities.get(section.parent_id, ""))
            if (name.casefold(), parent) in seen:
                continue
            seen.add((name.casefold(), parent))
            entities.append(Entity(source_id(section.id, "mention", match.start()), name, "npc", section.source,
                                   section.id, parent, description=section.raw_text, confidence=.68,
                                   evidence=["原文中的具名称谓；人物身份待审核"]))
    return entities


def detect_areas(sections, entities):
    by_section = {e.section_id: e for e in entities}
    section_by_id = {s.id: s for s in sections}
    for section in sections:
        match = AREA_PATTERN.match(section.name)
        named = section.level >= 3 and NAMED_AREA.search(section.name)
        if not (match and section.kind == "area") and not named:
            continue
        parent = section_by_id.get(section.parent_id)
        location = None
        while parent:
            candidate = by_section.get(parent.id)
            if candidate and candidate.kind == "location":
                location = candidate
                break
            parent = section_by_id.get(parent.parent_id)
        if not match and (not location or section.id in by_section):
            continue
        entities.append(Entity(source_id(section.id, "entity"), match[2] if match else section.name, "area", section.source,
                               section.id, location.id if location else "", match[1] if match else "", section.raw_text,
                               confidence=.95 if location else .75,
                               evidence=["区域编号标题", "所属地点层级" if location else "所属地点待审核"]))
    return entities

