"""Organization member management and API key issuance (administrator-only)."""
from __future__ import annotations

from datetime import UTC

from flask import Blueprint, g, jsonify, request

from app.api.auth_decorators import login_required, permission_required
from app.extensions import db
from app.models.api_key import ApiKey
from app.services import auth_service
from app.utils.security import hash_api_key
from app.utils.tokens import generate_api_key

admin_bp = Blueprint("admin", __name__, url_prefix="/api/v1/admin")


@admin_bp.post("/members")
@login_required
@permission_required("org:manage_members")
def invite_member():
    body = request.get_json(force=True, silent=True) or {}
    user = auth_service.invite_user(
        organization_id=g.current_user.organization_id,
        email=body.get("email", ""),
        password=body.get("password", ""),
        full_name=body.get("full_name", ""),
        role=body.get("role", "viewer"),
    )
    return jsonify({"id": str(user.id), "email": user.email, "role": user.role}), 201


@admin_bp.get("/members")
@login_required
@permission_required("org:manage_members")
def list_members():
    from app.repositories import user_repository
    users = user_repository.list_by_organization(g.current_user.organization_id)
    return jsonify([
        {"id": str(u.id), "email": u.email, "full_name": u.full_name, "role": u.role, "is_active": u.is_active}
        for u in users
    ])


@admin_bp.post("/api-keys")
@login_required
@permission_required("apikey:manage")
def create_api_key():
    body = request.get_json(force=True, silent=True) or {}
    raw_key = generate_api_key()
    api_key = ApiKey(
        organization_id=g.current_user.organization_id,
        user_id=g.current_user.id,
        name=body.get("name", "Unnamed key"),
        key_hash=hash_api_key(raw_key),
        key_prefix=raw_key[:12],
    )
    db.session.add(api_key)
    db.session.commit()
    # The raw key is returned exactly once; only its hash is ever persisted.
    return jsonify({"id": str(api_key.id), "name": api_key.name, "api_key": raw_key}), 201


@admin_bp.delete("/api-keys/<uuid:key_id>")
@login_required
@permission_required("apikey:manage")
def revoke_api_key(key_id):
    from datetime import datetime
    api_key = ApiKey.query.get(key_id)
    if api_key is None or str(api_key.organization_id) != str(g.current_user.organization_id):
        from app.services.asset_service import AssetNotFoundError
        raise AssetNotFoundError(str(key_id))
    api_key.revoked_at = datetime.now(UTC)
    db.session.add(api_key)
    db.session.commit()
    return "", 204
