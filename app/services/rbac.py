"""Role-based access control: pure functions over role/permission strings.

Kept independent of the ORM and Flask request context so permission
logic can be unit tested directly, and so it can be reused by both the
HTTP layer (decorators) and background jobs (which have no request).
"""
from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    ADMINISTRATOR = "administrator"
    EDITOR = "editor"
    VIEWER = "viewer"


# Permission catalogue. Keys are capability names used throughout the
# services/API layer; values are the roles allowed to perform them.
_PERMISSIONS: dict[str, set[str]] = {
    "asset:upload": {Role.ADMINISTRATOR, Role.EDITOR},
    "asset:update": {Role.ADMINISTRATOR, Role.EDITOR},
    "asset:delete": {Role.ADMINISTRATOR, Role.EDITOR},
    "asset:restore": {Role.ADMINISTRATOR, Role.EDITOR},
    "asset:view": {Role.ADMINISTRATOR, Role.EDITOR, Role.VIEWER},
    "asset:download": {Role.ADMINISTRATOR, Role.EDITOR, Role.VIEWER},
    "folder:manage": {Role.ADMINISTRATOR, Role.EDITOR},
    "share:create": {Role.ADMINISTRATOR, Role.EDITOR},
    "share:revoke": {Role.ADMINISTRATOR, Role.EDITOR},
    "org:manage_members": {Role.ADMINISTRATOR},
    "org:manage_settings": {Role.ADMINISTRATOR},
    "org:view_audit_log": {Role.ADMINISTRATOR},
    "org:view_analytics": {Role.ADMINISTRATOR, Role.EDITOR},
    "apikey:manage": {Role.ADMINISTRATOR},
}
# Normalize the value sets to plain strings so callers can pass either
# the Role enum or a raw string loaded from the database.
_PERMISSIONS = {k: {r.value for r in v} for k, v in _PERMISSIONS.items()}


class PermissionDenied(Exception):
    pass


def role_has_permission(role: str, permission: str) -> bool:
    allowed = _PERMISSIONS.get(permission)
    if allowed is None:
        raise KeyError(f"Unknown permission: {permission}")
    return role in allowed


def require_permission(role: str, permission: str) -> None:
    if not role_has_permission(role, permission):
        raise PermissionDenied(
            f"Role '{role}' does not have permission '{permission}'."
        )


def is_same_organization(user_org_id: str, resource_org_id: str) -> bool:
    """The single rule that enforces workspace isolation: a resource is only
    visible/usable if its organization_id matches the caller's.
    """
    return bool(user_org_id) and user_org_id == resource_org_id
