"""Typography-based headings and sections; source wording is never rewritten."""
import re
from collections import Counter

from app.document.models import Section, source_id

AREA_PATTERN = re.compile(r"^(?:(?:Area|Room|区域|房间)\s*)?([A-Za-z]?\d+[A-Za-z]?)\s*[.:：、]\s*(.+)$", re.I)
CHAPTER_PATTERN = re.compile(r"^(?:Chapter\s+\w+|Part\s+\w+|第.+[章节部])", re.I)


def build_sections(document):
    frequency = Counter()
    for page in document.pages:
        for block in page.blocks:
            if not block.suppressed:
                for span in block.spans:
                    frequency[round(span.size, 1)] += len(span.text)
    body = frequency.most_common(1)[0][0] if frequency else 10
    sizes = sorted({round(span.size, 1) for page in document.pages for block in page.blocks
                    if not block.suppressed and block.kind == "paragraph" and not CHAPTER_PATTERN.match(block.raw_text)
                    for span in block.spans if span.size > body * 1.12}, reverse=True)
    sections, stack = [], []
    current = None
    for page in document.pages:
        for block in sorted(page.blocks, key=lambda b: b.order):
            if block.suppressed:
                continue
            text = block.raw_text.strip()
            size = max((span.size for span in block.spans), default=body)
            area = AREA_PATTERN.match(text) if len(text) < 160 else None
            chapter = CHAPTER_PATTERN.match(text)
            bold = bool(block.spans) and all(span.bold for span in block.spans)
            heading = block.kind == "paragraph" and len(text) < 160 and (
                area or chapter or size > body * 1.12 or (bold and len(text) < 65))
            if heading:
                level = 1 if chapter else (4 if area else min(3, 2 + sum(s > size + .1 for s in sizes)))
                block.kind, block.heading_level = "heading", level
                while stack and stack[-1].level >= level:
                    stack.pop()
                current = Section(source_id(block.id, "section"), text, block.source, level,
                                  stack[-1].id if stack else "", kind="chapter" if chapter else "area" if area else "section",
                                  confidence=.92 if area or chapter else .75,
                                  evidence=[f"字号 {size:g} / 正文字号 {body:g}", "编号标题" if area else "标题样式"])
                sections.append(current)
                stack.append(current)
            if current is None:
                current = Section(source_id(document.id, "unassigned"), "Unassigned Content", block.source)
                sections.append(current)
            current.block_ids.append(block.id)
            current.raw_text += ("\n\n" if current.raw_text else "") + block.raw_text
    return sections
