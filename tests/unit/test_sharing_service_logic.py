"""Exercises the pure validation branches of sharing_service.validate_access
against a lightweight stand-in object (not the real SQLAlchemy ShareLink
model, which needs a live app/DB — see tests/integration/test_sharing.py),
so link expiry/revocation/view-limit/password logic is covered without a
database.
"""
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest

from app.services.sharing_service import (
    ShareLinkExpiredError,
    ShareLinkPasswordIncorrectError,
    ShareLinkPasswordRequiredError,
    ShareLinkRevokedError,
    ShareLinkViewLimitReachedError,
    validate_access,
)
from app.utils.security import hash_password


@dataclass
class FakeShareLink:
    revoked_at: datetime | None = None
    expires_at: datetime | None = None
    max_views: int | None = None
    view_count: int = 0
    password_hash: str | None = None

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    @property
    def is_view_limit_reached(self) -> bool:
        return self.max_views is not None and self.view_count >= self.max_views


def test_validate_access_allows_fresh_link():
    link = FakeShareLink()
    validate_access(link)  # should not raise


def test_validate_access_rejects_revoked():
    link = FakeShareLink(revoked_at=datetime.now(UTC))
    with pytest.raises(ShareLinkRevokedError):
        validate_access(link)


def test_validate_access_rejects_expired():
    link = FakeShareLink(expires_at=datetime.now(UTC) - timedelta(hours=1))
    with pytest.raises(ShareLinkExpiredError):
        validate_access(link)


def test_validate_access_rejects_view_limit_reached():
    link = FakeShareLink(max_views=3, view_count=3)
    with pytest.raises(ShareLinkViewLimitReachedError):
        validate_access(link)


def test_validate_access_requires_password_when_set():
    link = FakeShareLink(password_hash=hash_password("secret123"))
    with pytest.raises(ShareLinkPasswordRequiredError):
        validate_access(link)


def test_validate_access_rejects_wrong_password():
    link = FakeShareLink(password_hash=hash_password("secret123"))
    with pytest.raises(ShareLinkPasswordIncorrectError):
        validate_access(link, password_attempt="wrong")


def test_validate_access_accepts_correct_password():
    link = FakeShareLink(password_hash=hash_password("secret123"))
    validate_access(link, password_attempt="secret123")  # should not raise


def test_validate_access_checks_revocation_before_expiry():
    """Revocation should be caught first, regardless of expiry state."""
    link = FakeShareLink(
        revoked_at=datetime.now(UTC),
        expires_at=datetime.now(UTC) - timedelta(hours=1),
    )
    with pytest.raises(ShareLinkRevokedError):
        validate_access(link)
