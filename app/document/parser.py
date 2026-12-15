"""Page-level native extraction. Coordinates are unrotated PDF points."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from app.analysis.models import checkpoint
from app.document.models import Block, Document, Page, Source, Span, source_id
from app.pdf.extractor import open_document


def parse_pdf(path: Path, password="", cancel=None, progress=None, page_callback=None, cached_pages=None) -> Document:
    digest = sha256(path.read_bytes()).hexdigest()
    document = Document(source_id(digest), path.name, digest, f"documents/{digest}.pdf")
    with open_document(path, password) as pdf:
        for index, page in enumerate(pdf):
            checkpoint(cancel)
            cached = (cached_pages or {}).get(index + 1)
            if cached and cached.source.document_id == document.id:
                document.pages.append(cached)
                if progress:
                    progress(f"复用页面缓存 {index + 1}/{len(pdf)}", round((index + 1) / len(pdf) * 45))
                continue
            def source(box):
                return Source(document.id, path.name, index + 1, list(box))
            # get_text/get_drawings return unrotated coordinates even on rotated pages.
            width, height = page.cropbox.width, page.cropbox.height
            result = Page(source_id(document.id, index), source([0, 0, width, height]), width, height)
            native = page.get_text("dict", flags=3)
            for number, block in enumerate(native["blocks"]):
                if block["type"] != 0:
                    continue
                spans = []
                lines = []
                for line in block["lines"]:
                    lines.append("".join(s["text"] for s in line["spans"]))
                    for span in line["spans"]:
                        spans.append(Span(span["text"], span["size"], span["font"],
                                          bool(span["flags"] & 16), bool(span["flags"] & 2)))
                result.blocks.append(Block(source_id(result.id, "block", number), source(block["bbox"]),
                                           "\n".join(lines), spans))
            for image in page.get_image_info():
                ix0, iy0, ix1, iy1 = image["bbox"]
                for block in result.blocks:
                    x0, y0, x1, y1 = block.source.bbox
                    if ix0 <= x0 and iy0 <= y0 and ix1 >= x1 and iy1 >= y1:
                        block.kind = "image_label"
            for drawing in page.get_drawings():
                box = list(drawing["rect"])
                result.vectors.append(box)
                if drawing.get("fill") is not None or any(item[0] == "re" for item in drawing["items"]):
                    for block in result.blocks:
                        x0, y0, x1, y1 = block.source.bbox
                        if box[0] <= x0 and box[1] <= y0 and box[2] >= x1 and box[3] >= y1:
                            block.kind = "boxed_text"
            try:
                tables = page.find_tables().tables
                for i, table in enumerate(tables):
                    rows = [[cell or "" for cell in row] for row in table.extract()]
                    result.blocks.append(Block(source_id(result.id, "table", i), source(table.bbox),
                                               "\n".join(" | ".join(row) for row in rows), kind="table", rows=rows))
                    # Keep original blocks available but exclude duplicate cells from journals.
                    for block in result.blocks[:-1]:
                        x0, y0, x1, y1 = block.source.bbox
                        bx0, by0, bx1, by1 = table.bbox
                        if bx0 - 2 <= x0 and by0 - 2 <= y0 and bx1 + 2 >= x1 and by1 + 2 >= y1:
                            block.suppressed = True
            except Exception as error:
                result.warnings.append(f"表格识别失败：{type(error).__name__}")
            if not any(block.raw_text.strip() for block in result.blocks):
                result.warnings.append("无原生文字；扫描页待 OCR / 人工审核。")
            document.pages.append(result)
            if page_callback:
                page_callback(result)
            if progress:
                progress(f"分析页面 {index + 1}/{len(pdf)}", round((index + 1) / len(pdf) * 45))
    document.complete = True
    reconstruct_order(document)
    return document


def reconstruct_order(document: Document) -> None:
    """Repeated margins and two-column ordering with full-width section anchors."""
    repeated = Counter()
    for page in document.pages:
        repeated.update({block.raw_text.strip().casefold() for block in page.blocks
                         if block.source.bbox[1] < page.height * .09 or block.source.bbox[3] > page.height * .92})
    for page in document.pages:
        for block in page.blocks:
            margin = block.source.bbox[1] < page.height * .09 or block.source.bbox[3] > page.height * .92
            text = block.raw_text.strip()
            if margin and (text.isdecimal() or (len(document.pages) >= 3 and
                           repeated[text.casefold()] >= max(3, len(document.pages) * .5))):
                block.suppressed = True
        middle = page.width / 2
        left = [b for b in page.blocks if b.source.bbox[2] < middle + 12]
        right = [b for b in page.blocks if b.source.bbox[0] > middle - 12]
        columns = bool(left and right and any(abs(a.source.bbox[1] - b.source.bbox[1]) < 100
                                             for a in left for b in right))
        anchors = sorted([b for b in page.blocks if b not in left and b not in right], key=lambda b: b.source.bbox[1]) if columns else []
        def key(block):
            x0, y0, x1, _ = block.source.bbox
            band = sum(a.source.bbox[1] < y0 for a in anchors)
            block.column = (1 if x0 >= middle - 12 else 0) if columns else 0
            return band, block.column, y0, x0
        ordered = sorted(page.blocks, key=key)
        for order, block in enumerate(ordered):
            block.order = order
