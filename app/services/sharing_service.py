"""Secure, expiring share-link generation and validation.

validate_access() is intentionally free of any Flask-SQLAlchemy import
at module level: it only reads plain attributes off whatever `link`
object it is given, so it is unit-testable against a lightweight
stand-in (see tests/unit/test_sharing_service_logic.py) even in an
environment where Flask-SQLAlchemy is not installed. The functions
that persist a ShareLink import `app.extensions.db` and the ORM model
lazily, inside their own bodies.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING

from app.utils.security import hash_password, verify_password
from app.utils.tokens import compute_expiry, generate_share_token, is_expired

if TYPE_CHECKING:
    from app.models.share_link import ShareLink


class ShareLinkError(Exception):
    pass


class ShareLinkExpiredError(ShareLinkError):
    pass


class ShareLinkRevokedError(ShareLinkError):
    pass


class ShareLinkViewLimitReachedError(ShareLinkError):
    pass


class ShareLinkPasswordRequiredError(ShareLinkError):
    pass


class ShareLinkPasswordIncorrectError(ShareLinkError):
    pass


def create_share_link(asset_id, created_by_id, ttl_hours: float | None = 168,
                       password: str | None = None, allow_download: bool = True,
                       max_views: int | None = None) -> ShareLink:
    from app.extensions import db
    from app.models.share_link import ShareLink
    link = ShareLink(
        asset_id=asset_id,
        created_by_id=created_by_id,
        token=generate_share_token(),
        password_hash=hash_password(password) if password else None,
        allow_download=allow_download,
        max_views=max_views,
        expires_at=compute_expiry(ttl_hours),
    )
    db.session.add(link)
    db.session.commit()
    return link


def revoke_share_link(link: ShareLink) -> None:
    from app.extensions import db
    link.revoked_at = datetime.now(UTC)
    db.session.add(link)
    db.session.commit()


def validate_access(link: ShareLink, password_attempt: str | None = None) -> None:
    """Raise the appropriate ShareLinkError if the link cannot currently be
    used; otherwise return normally. Does not increment view_count (the
    caller does that only after a successful access, see register_view).
    """
    if link.is_revoked:
        raise ShareLinkRevokedError("This share link has been revoked.")
    if is_expired(link.expires_at):
        raise ShareLinkExpiredError("This share link has expired.")
    if link.is_view_limit_reached:
        raise ShareLinkViewLimitReachedError("This share link has reached its view limit.")
    if link.password_hash:
        if not password_attempt:
            raise ShareLinkPasswordRequiredError("A password is required to access this link.")
        if not verify_password(password_attempt, link.password_hash):
            raise ShareLinkPasswordIncorrectError("Incorrect password.")


def register_view(link: ShareLink) -> None:
    from app.extensions import db
    link.view_count += 1
    db.session.add(link)
    db.session.commit()
