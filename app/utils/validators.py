"""Pure validation helpers with no framework/DB dependency.

Kept dependency-free on purpose so they can be unit tested without a
Flask application context, a database connection, or any third-party
package that may not be installed in a given environment.
"""
from __future__ import annotations

import os
import re

# Allow-listed upload types: common image, PDF and office/document formats.
ALLOWED_EXTENSIONS = {
    "jpg", "jpeg", "png", "gif", "webp", "bmp", "tiff",
    "pdf",
    "doc", "docx", "xls", "xlsx", "ppt", "pptx",
    "txt", "csv", "md",
}

ALLOWED_MIME_TYPES = {
    "image/jpeg", "image/png", "image/gif", "image/webp", "image/bmp", "image/tiff",
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain", "text/csv", "text/markdown",
}

# Per-file size ceiling, in bytes (100 MB). Organization-level quotas are
# enforced separately in the storage quota service.
MAX_FILE_SIZE_BYTES = 100 * 1024 * 1024

_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._\- ]+$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class ValidationError(ValueError):
    """Raised by validators below; callers map this to HTTP 400."""


def get_extension(filename: str) -> str:
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()


def is_allowed_extension(filename: str) -> bool:
    return get_extension(filename) in ALLOWED_EXTENSIONS


def is_allowed_mime_type(mime_type: str) -> bool:
    return (mime_type or "").lower() in ALLOWED_MIME_TYPES


def validate_file_size(size_bytes: int, max_bytes: int = MAX_FILE_SIZE_BYTES) -> None:
    if size_bytes is None or size_bytes <= 0:
        raise ValidationError("File is empty.")
    if size_bytes > max_bytes:
        raise ValidationError(
            f"File exceeds maximum allowed size of {max_bytes} bytes."
        )


def validate_upload(filename: str, mime_type: str, size_bytes: int,
                     max_bytes: int = MAX_FILE_SIZE_BYTES) -> None:
    """Run all three upload checks; raises ValidationError on the first failure."""
    if not is_allowed_extension(filename):
        raise ValidationError(
            f"File extension '.{get_extension(filename)}' is not permitted."
        )
    if not is_allowed_mime_type(mime_type):
        raise ValidationError(f"MIME type '{mime_type}' is not permitted.")
    validate_file_size(size_bytes, max_bytes)


def sanitize_filename(filename: str) -> str:
    """Strip any directory component and replace unsafe characters.

    This is the primary defense against path traversal in uploaded
    filenames (e.g. "../../etc/passwd" or "..\\windows\\system32").
    Backslashes are normalized to forward slashes first so a
    Windows-style traversal attempt is stripped the same way on any
    host OS, since os.path.basename only treats '/' as a separator
    on POSIX.
    """
    filename = (filename or "").replace("\\", "/")
    # Drop any path component the client might have sent.
    filename = os.path.basename(filename)
    filename = filename.replace("\x00", "")
    if filename in ("", ".", ".."):
        return "unnamed"
    cleaned = re.sub(r"[^A-Za-z0-9._\-]", "_", filename)
    cleaned = cleaned.lstrip(".")  # avoid hidden files / dotfile traversal tricks
    return cleaned or "unnamed"


def assert_no_path_traversal(path_component: str) -> None:
    """Raise ValidationError if a storage-key component tries to escape its scope."""
    if path_component is None:
        raise ValidationError("Missing path component.")
    normalized = path_component.replace("\\", "/")
    if ".." in normalized.split("/"):
        raise ValidationError("Path traversal detected.")
    if normalized.startswith("/"):
        raise ValidationError("Absolute paths are not permitted.")


def is_valid_email(email: str) -> bool:
    return bool(email) and bool(_EMAIL_RE.match(email))


def is_valid_password(password: str) -> bool:
    """Minimum policy: at least 8 chars, 1 letter, 1 digit."""
    if not password or len(password) < 8:
        return False
    return bool(re.search(r"[A-Za-z]", password)) and bool(re.search(r"\d", password))


def is_valid_slug(slug: str) -> bool:
    return bool(slug) and bool(_SLUG_RE.match(slug))


def clamp_pagination(page: int | None, per_page: int | None,
                      default_per_page: int = 20, max_per_page: int = 100) -> tuple[int, int]:
    try:
        page = int(page) if page is not None else 1
    except (TypeError, ValueError):
        page = 1
    try:
        per_page = int(per_page) if per_page is not None else default_per_page
    except (TypeError, ValueError):
        per_page = default_per_page
    page = max(page, 1)
    per_page = min(max(per_page, 1), max_per_page)
    return page, per_page
