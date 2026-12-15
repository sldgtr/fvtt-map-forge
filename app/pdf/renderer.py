import logging
import math
from pathlib import Path

from app.image.image_loader import MAX_PIXELS, MapImage, from_bytes
from app.pdf.extractor import open_document


def render_page(path: Path, page: int, dpi: int = 150, password: str = "", preview: bool = False) -> MapImage:
    import pymupdf
    with open_document(path, password) as doc:
        if not 1 <= page <= len(doc):
            raise ValueError("PDF 页码超出范围。")
        source = doc[page - 1]
        scale = dpi / 72
        if preview:
            scale = min(scale, 1200 / max(source.rect.width, source.rect.height))
        width, height = math.ceil(source.rect.width * scale), math.ceil(source.rect.height * scale)
        if width * height > MAX_PIXELS:
            raise ValueError("渲染结果超过 1.5 亿像素，请降低 DPI。")
        pix = source.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False)
        metadata = {"source": path.name, "page": page, "method": "page_render",
                    "dpi": scale * 72, "original_width": pix.width, "original_height": pix.height}
        logging.getLogger(__name__).info("Rendered PDF %s page=%d size=%dx%d", path.name, page, pix.width, pix.height)
        return from_bytes(pix.tobytes("png"), metadata)
