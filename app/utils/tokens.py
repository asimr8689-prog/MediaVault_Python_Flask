"""Secure token generation for storage keys, share links, and API keys.

All tokens are generated with `secrets` (CSPRNG) and stored only in
hashed form (see `security.py`) so a stolen database snapshot never
exposes a usable share link or API key.
"""
from __future__ import annotations

import secrets
import string
from datetime import UTC, datetime, timedelta

_ALPHABET = string.ascii_letters + string.digits


def generate_storage_key(organization_id: str, asset_uuid: str, extension: str) -> str:
    """Build a unique, non-guessable object storage key.

    Namespacing by organization id keeps each org's assets in their own
    "directory" inside the bucket, which both avoids collisions and
    makes bulk operations (e.g. export, deletion on org close) cheap.
    """
    ext = f".{extension}" if extension and not extension.startswith(".") else extension
    return f"orgs/{organization_id}/assets/{asset_uuid}{ext}"


def generate_share_token(length: int = 32) -> str:
    return "".join(secrets.choice(_ALPHABET) for _ in range(length))


def generate_api_key(prefix: str = "mvk") -> str:
    """Return a user-facing API key string; only its hash is persisted."""
    return f"{prefix}_{secrets.token_urlsafe(32)}"


def compute_expiry(hours: float | None) -> datetime | None:
    if hours is None:
        return None
    return datetime.now(UTC) + timedelta(hours=hours)


def is_expired(expires_at: datetime | None, now: datetime | None = None) -> bool:
    if expires_at is None:
        return False
    now = now or datetime.now(UTC)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    return now >= expires_at
