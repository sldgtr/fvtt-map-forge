"""Semantic Journal candidates, separate from Foundry JSON and source text."""
import re
from html import escape

from app.document.models import Journal, JournalPage, source_id


def block_html(block):
    if block.suppressed or block.kind == "image_label":
        return ""
    if block.kind == "table":
        return "<table>" + "".join("<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{escape(cell)}</{'th' if i == 0 else 'td'}>" for cell in row) + "</tr>" for i, row in enumerate(block.rows)) + "</table>"
    text = block.raw_text
    pieces, cursor = [], 0
    for span in block.spans:
        start = text.find(span.text, cursor)
        if start < 0:
            continue
        pieces.append(escape(re.sub(r"\s+", " ", text[cursor:start])))
        value = escape(span.text)
        if span.bold:
            value = f"<strong>{value}</strong>"
        if span.italic:
            value = f"<em>{value}</em>"
        pieces.append(value)
        cursor = start + len(span.text)
    pieces.append(escape(re.sub(r"\s+", " ", text[cursor:])))
    formatted = "".join(pieces)
    if block.kind == "heading":
        level = min(6, max(1, block.heading_level))
        return f"<h{level}>{formatted}</h{level}>"
    if block.kind == "boxed_text":
        return f'<blockquote data-audience="{escape(block.audience)}">{formatted}</blockquote>'
    if re.match(r"^\s*[•●\-]\s+", text):
        return "<ul>" + "".join(f"<li>{escape(re.sub(r'^\s*[•●\-]\s*', '', line))}</li>" for line in text.splitlines() if line.strip()) + "</ul>"
    return f"<p>{formatted}</p>"


def build_journals(graph, grouping="location"):
    if grouping not in ("location", "section"):
        raise ValueError("Journal 分组只能为 location 或 section。")
    blocks = {b.id: b for d in graph.documents for p in d.pages for b in p.blocks}
    sections = {s.id: s for s in graph.sections}
    location_sections = {e.section_id for e in graph.entities if e.kind == "location"}
    groups = {}
    previous = {j.id: j for j in graph.journals}
    for section in graph.sections:
        group = section
        if grouping == "location":
            parent = section
            while parent:
                if parent.id in location_sections:
                    group = parent
                    break
                parent = sections.get(parent.parent_id)
        key = source_id(group.id, "journal", grouping)
        if key not in groups:
            groups[key] = Journal(key, group.name)
        html = "\n".join(block_html(blocks[key]) for key in section.block_ids if key in blocks)
        groups[key].pages.append(JournalPage(source_id(section.id, "journal-page"), section.name, section.source,
                                             section.id, html, section.audience))
    # Explicitly reviewed edits survive candidate regeneration under the same grouping.
    graph.journals = [previous[j.id] if j.id in previous and previous[j.id].status == "accepted" else j for j in groups.values()]
    return graph.journals
