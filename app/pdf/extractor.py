"""PyMuPDF operations open and close their own document in a serial PDF worker."""
import logging
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import RLock

import pymupdf

from app.image.image_loader import MapImage, from_bytes


class PasswordRequired(ValueError):
    pass


PDF_LOCK = RLock()


@contextmanager
def open_document(path: Path, password: str = ""):
    with PDF_LOCK, pymupdf.open(path) as doc:
        if doc.needs_pass and not doc.authenticate(password):
            raise PasswordRequired("PDF 需要密码，或密码不正确。")
        if not doc.is_pdf:
            raise ValueError("文件不是有效的 PDF。")
        yield doc


@dataclass(frozen=True)
class EmbeddedImage:
    page: int
    xref: int
    smask: int
    width: int
    height: int


def page_count(path: Path, password: str = "") -> int:
    with open_document(path, password) as doc:
        logging.getLogger(__name__).info("PDF loaded %s: %d pages", path, len(doc))
        return len(doc)


def list_images(path: Path, page: int | None = None, password: str = "") -> list[EmbeddedImage]:
    found = []
    with open_document(path, password) as doc:
        pages = [page - 1] if page is not None else range(len(doc))
        for index in pages:
            seen = set()
            try:
                for xref, smask, width, height, *_ in doc[index].get_images(full=True):
                    if xref and xref not in seen:
                        found.append(EmbeddedImage(index + 1, xref, smask, width, height))
                        seen.add(xref)
            except Exception:
                logging.getLogger(__name__).exception("Cannot enumerate PDF page %s", index + 1)
    return found


def extract_image(path: Path, entry: EmbeddedImage, password: str = "") -> MapImage:
    with open_document(path, password) as doc:
        extracted = doc.extract_image(entry.xref)
        if not extracted:
            raise ValueError("此 PDF 图像无法单独提取，请改用页面渲染。")
        metadata = {"source": path.name, "page": entry.page, "xref": entry.xref,
                    "original_width": entry.width, "original_height": entry.height,
                    "original_format": extracted["ext"], "method": "embedded_image"}
        data = extracted["image"]
        if entry.smask:
            base = pymupdf.Pixmap(doc, entry.xref)
            mask = pymupdf.Pixmap(doc, entry.smask)
            if base.colorspace and base.colorspace.n > 3:
                base = pymupdf.Pixmap(pymupdf.csRGB, base)
            data = pymupdf.Pixmap(base, mask).tobytes("png")
            metadata["soft_mask_applied"] = True
        logging.getLogger(__name__).info("Extracted PDF %s page=%d xref=%d", path.name, entry.page, entry.xref)
        return from_bytes(data, metadata)
