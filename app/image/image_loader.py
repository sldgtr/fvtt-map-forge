"""Image bytes and metadata; independent of the Qt display cache."""
import io
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageOps

MAX_PIXELS = 150_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
SUPPORTED_FORMATS = {"PNG", "JPEG", "WEBP"}


@dataclass(frozen=True)
class MapImage:
    data: bytes = field(repr=False)
    width: int
    height: int
    format: str
    metadata: dict[str, Any] = field(default_factory=dict)
    preview: tuple[bytes, int, int] | None = field(default=None, repr=False, compare=False)

    @property
    def extension(self) -> str:
        return {"JPEG": "jpg", "PNG": "png", "WEBP": "webp"}[self.format]

    def open(self) -> Image.Image:
        return Image.open(io.BytesIO(self.data))


def from_bytes(data: bytes, metadata: dict[str, Any] | None = None) -> MapImage:
    with Image.open(io.BytesIO(data)) as source:
        if source.width * source.height > MAX_PIXELS:
            raise ValueError("图像超过 1.5 亿像素，请先裁剪或降低 PDF 渲染分辨率。")
        source.load()  # Reject truncated files before accepting them into a project.
        info = dict(metadata or {})
        fmt = source.format or "PNG"
        width, height = source.size
        orientation = source.getexif().get(274, 1)
        if orientation != 1 or fmt not in SUPPORTED_FORMATS:
            normalized = ImageOps.exif_transpose(source).convert("RGBA")
            output = io.BytesIO()
            normalized.save(output, "PNG")
            data, fmt = output.getvalue(), "PNG"
            width, height = normalized.size
            info["normalized"] = True
            source = normalized
        # Prepare the display cache in the IO worker, before releasing the decoded
        # source. Qt never decodes the full-resolution file on the GUI thread.
        source.thumbnail((3072, 3072), Image.Resampling.LANCZOS)
        preview = _rgb_preview(source)
        return MapImage(data, width, height, fmt, info, preview)


def load_image(path: Path) -> MapImage:
    logging.getLogger(__name__).info("Loading image %s", path)
    return from_bytes(path.read_bytes(), {"source": path.name, "method": "image_import"})


def preview_rgb(asset: MapImage, limit: int = 3072) -> tuple[bytes, int, int]:
    if asset.preview is not None and limit == 3072:
        return asset.preview
    with asset.open() as im:
        im.thumbnail((limit, limit), Image.Resampling.LANCZOS)
        return _rgb_preview(im)


def _rgb_preview(image: Image.Image) -> tuple[bytes, int, int]:
    rgba = image.convert("RGBA")
    backdrop = Image.new("RGBA", rgba.size, (35, 38, 44, 255))
    backdrop.alpha_composite(rgba)
    rgb = backdrop.convert("RGB")
    return rgb.tobytes(), rgb.width, rgb.height
