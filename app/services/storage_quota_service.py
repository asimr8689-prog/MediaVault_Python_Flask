"""Per-organization storage usage tracking and quota enforcement.

Kept as small, independently testable pure functions plus a thin
persistence wrapper, so the quota arithmetic itself (the part most
likely to have an off-by-one or race condition) can be unit tested
without a database.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # import-time-only; keeps this module free of a hard
    # dependency on Flask-SQLAlchemy so the pure functions below remain
    # unit-testable even where that package is not installed.
    from app.models.organization import Organization


class StorageQuotaExceededError(Exception):
    def __init__(self, requested_bytes: int, available_bytes: int):
        self.requested_bytes = requested_bytes
        self.available_bytes = available_bytes
        super().__init__(
            f"Upload of {requested_bytes} bytes would exceed quota; "
            f"{available_bytes} bytes available."
        )


def would_exceed_quota(used_bytes: int, limit_bytes: int, additional_bytes: int) -> bool:
    return (used_bytes + additional_bytes) > limit_bytes


def remaining_bytes(used_bytes: int, limit_bytes: int) -> int:
    return max(limit_bytes - used_bytes, 0)


def usage_percentage(used_bytes: int, limit_bytes: int) -> float:
    if limit_bytes <= 0:
        return 100.0
    return round((used_bytes / limit_bytes) * 100, 2)


def assert_within_quota(organization: Organization, additional_bytes: int) -> None:
    if would_exceed_quota(organization.storage_used_bytes, organization.storage_limit_bytes, additional_bytes):
        raise StorageQuotaExceededError(
            additional_bytes, remaining_bytes(organization.storage_used_bytes, organization.storage_limit_bytes)
        )


def apply_delta(organization: Organization, delta_bytes: int) -> None:
    """Adjust storage_used_bytes by delta_bytes (positive on upload, negative
    on permanent delete). Clamped at zero to tolerate any historical drift.
    """
    from app.extensions import db  # imported lazily; see module docstring
    organization.storage_used_bytes = max(organization.storage_used_bytes + delta_bytes, 0)
    db.session.add(organization)
    db.session.commit()
