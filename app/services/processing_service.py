"""Media processing: thumbnails, dimension/format extraction, multi-size renditions.

This module only depends on Pillow (PIL) and the stdlib, so — unlike
most of the rest of the application — it can genuinely run in any
environment that has Pillow installed, with no Flask app context,
database, or object storage required. It is designed to be called
from inside an RQ background job (see app/jobs/tasks.py) but takes
plain file paths / bytes so it is trivial to unit test directly.
"""
from __future__ import annotations

import io
import os
from dataclasses import dataclass, field

from PIL import Image, ImageOps

# (name, max_dimension_px) — each rendition is a square-bounded resize
# that preserves aspect ratio.
THUMBNAIL_SIZES: list[tuple[str, int]] = [
    ("small", 150),
    ("medium", 400),
    ("large", 800),
]

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "gif", "webp", "bmp", "tiff"}


@dataclass
class ImageMetadata:
    width: int
    height: int
    format: str
    mode: str
    is_animated: bool = False
    extra: dict = field(default_factory=dict)


class UnsupportedMediaError(Exception):
    pass


def is_processable_image(extension: str) -> bool:
    return (extension or "").lower().lstrip(".") in IMAGE_EXTENSIONS


def extract_image_metadata(path: str) -> ImageMetadata:
    try:
        with Image.open(path) as img:
            img.load()
            return ImageMetadata(
                width=img.width,
                height=img.height,
                format=(img.format or "").upper(),
                mode=img.mode,
                is_animated=getattr(img, "is_animated", False),
                extra={"frames": getattr(img, "n_frames", 1)},
            )
    except Exception as exc:  # Pillow raises several distinct error types
        raise UnsupportedMediaError(f"Could not read image metadata: {exc}") from exc


def generate_thumbnail(source_path: str, max_dimension: int) -> bytes:
    """Return JPEG-encoded thumbnail bytes, bounded to max_dimension on
    its longest side, preserving aspect ratio. EXIF orientation is
    applied first so rotated phone photos thumbnail correctly.
    """
    with Image.open(source_path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        img.thumbnail((max_dimension, max_dimension), Image.LANCZOS)
        buffer = io.BytesIO()
        img.save(buffer, format="JPEG", quality=85, optimize=True)
        return buffer.getvalue()


def generate_all_thumbnails(source_path: str) -> dict[str, bytes]:
    return {
        name: generate_thumbnail(source_path, size)
        for name, size in THUMBNAIL_SIZES
    }


def generate_multiple_sizes(source_path: str, sizes: list[int]) -> dict[int, bytes]:
    """Create additional custom-size renditions on demand (distinct from
    the fixed small/medium/large thumbnail set above), e.g. for a
    caller that needs a specific width for a particular UI surface.
    """
    return {size: generate_thumbnail(source_path, size) for size in sizes}


def extract_document_metadata(path: str, extension: str) -> dict:
    """Best-effort, dependency-free metadata for non-image documents.

    A full-text/PDF-page-count extractor would normally use a library
    such as pypdf or python-docx; those aren't part of this project's
    pinned stack, so this intentionally limits itself to filesystem
    level facts (size, extension) that are always obtainable, and
    leaves a documented extension point for richer extraction.
    """
    stat = os.stat(path)
    return {
        "extension": extension.lower(),
        "size_bytes": stat.st_size,
        "supports_rich_metadata": False,
    }
