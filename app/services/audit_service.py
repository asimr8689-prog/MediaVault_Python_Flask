"""Append-only audit logging.

A thin wrapper over the AuditLog model so every call site logs
consistently (same field names, same commit behavior). Intentionally
never updates or deletes rows.
"""
from __future__ import annotations

from app.extensions import db
from app.models.audit_log import AuditLog


def record_event(organization_id, user_id, action: str, resource_type: str,
                  resource_id: str | None = None, ip_address: str | None = None,
                  metadata: dict | None = None) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        ip_address=ip_address,
        metadata_json=metadata or {},
    )
    db.session.add(entry)
    db.session.commit()
    return entry


# Canonical action names, so call sites don't invent slightly different strings.
ACTION_ASSET_UPLOAD = "asset.upload"
ACTION_ASSET_DOWNLOAD = "asset.download"
ACTION_ASSET_UPDATE = "asset.update"
ACTION_ASSET_DELETE = "asset.delete"
ACTION_ASSET_RESTORE = "asset.restore"
ACTION_SHARE_CREATE = "share.create"
ACTION_SHARE_ACCESS = "share.access"
ACTION_SHARE_REVOKE = "share.revoke"
ACTION_AUTH_LOGIN = "auth.login"
ACTION_AUTH_LOGIN_FAILED = "auth.login_failed"
ACTION_AUTH_REGISTER = "auth.register"
