"""Original-byte extraction, occurrence deduplication and reversible processing."""
import io
from hashlib import sha256

import numpy as np
import pymupdf
from PIL import Image

from app.analysis.models import checkpoint
from app.document.models import Asset, Source, source_id
from app.image.image_loader import from_bytes
from app.pdf.extractor import EmbeddedImage, extract_image, open_document

CATEGORIES = ("battle_map", "regional_map", "world_map", "npc_portrait", "creature_art",
              "location_art", "handout", "item_art", "decorative", "unknown")


def extract_assets(path, document, password="", cancel=None, progress=None):
    assets, resources, by_hash = [], {}, {}
    with open_document(path, password) as pdf:
        for index, page in enumerate(pdf):
            checkpoint(cancel)
            masks = {row[0]: row[1] for row in page.get_images(full=True)}
            for number, info in enumerate(page.get_image_info(xrefs=True)):
                checkpoint(cancel)
                source = Source(document.id, document.name, index + 1, list(info["bbox"]))
                xref = info.get("xref", 0)
                method = "embedded_image"
                try:
                    if not xref:
                        raise ValueError("Inline image requires a composite crop")
                    image = extract_image(path, EmbeddedImage(index + 1, xref, masks.get(xref, 0),
                                                              info["width"], info["height"]), password)
                except (ValueError, RuntimeError):
                    image = render_region(path, source, password=password)
                    method = "composite_region"
                digest = sha256(image.data).hexdigest()
                matrix = list(info["transform"])
                if digest in by_hash:
                    original = by_hash[digest]
                    original.sources.append(source)
                    original.transforms.append(matrix)
                    continue
                key = f"assets/{digest}.{image.extension}"
                asset = Asset(source_id(document.id, "asset", digest), f"{path.stem} p{index + 1}-{number + 1}",
                              [source], key, image.width, image.height, image.format, method, digest,
                              transforms=[matrix])
                resources[key] = image.data
                by_hash[digest] = asset
                assets.append(asset)
            if progress:
                progress(f"提取原图 {index + 1}/{len(pdf)} · 唯一素材 {len(assets)}", 45 + round(15 * (index + 1) / len(pdf)))
    return assets, resources


def render_region(path, source, dpi=144, password=""):
    with open_document(path, password) as pdf:
        page = pdf[source.page - 1]
        clip = pymupdf.Rect(source.bbox)
        if clip.is_empty or clip.width * clip.height * (dpi / 72) ** 2 > 150_000_000:
            raise ValueError("裁剪范围无效或渲染尺寸过大。")
        # Source coordinates are unrotated; neutralize display rotation for exact crops.
        page.set_rotation(0)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), clip=clip, alpha=False)
        return from_bytes(pix.tobytes("png"), {"method": "composite_region", "page": source.page,
                                              "bbox": source.bbox, "dpi": dpi})


def add_crop(graph, resources, path, source, dpi=144, password=""):
    image = render_region(path, source, dpi, password)
    digest = sha256(image.data).hexdigest()
    key = f"assets/{digest}.png"
    asset = Asset(source_id(source.document_id, "crop", source.page, source.bbox, dpi),
                  f"{path.stem} p{source.page} crop", [source], key, image.width, image.height,
                  "PNG", "manual_crop", digest)
    x0, y0, x1, y1 = source.bbox
    asset.transforms = [[x1 - x0, 0, 0, y1 - y0, x0, y0]]
    if any(a.id == asset.id for a in graph.assets):
        return next(a for a in graph.assets if a.id == asset.id)
    graph.assets.append(asset)
    resources[key] = image.data
    return asset


def remove_flat_background(data: bytes, tolerance=24) -> bytes:
    """Optional local border-connected flat-color removal, not AI matting."""
    import cv2
    with Image.open(io.BytesIO(data)) as image:
        rgba = np.asarray(image.convert("RGBA")).copy()
    rgb = rgba[:, :, :3].astype(np.int16)
    border = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]])
    color = np.median(border, axis=0)
    mask = (np.max(np.abs(rgb - color), axis=2) <= tolerance).astype(np.uint8)
    _, labels = cv2.connectedComponents(mask)
    connected = np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]]))
    connected = connected[connected != 0]
    rgba[np.isin(labels, connected), 3] = 0
    buffer = io.BytesIO()
    Image.fromarray(rgba).save(buffer, "PNG")
    return buffer.getvalue()
