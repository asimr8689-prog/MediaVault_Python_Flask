from flask import Blueprint, current_app, g, jsonify, request

from app.api.auth_decorators import login_required
from app.services import audit_service, auth_service

auth_bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


@auth_bp.post("/register")
def register():
    body = request.get_json(force=True, silent=True) or {}
    organization, user = auth_service.register_organization_and_admin(
        org_name=body.get("organization_name", ""),
        org_slug=body.get("organization_slug", ""),
        email=body.get("email", ""),
        password=body.get("password", ""),
        full_name=body.get("full_name", ""),
    )
    audit_service.record_event(
        organization.id, user.id, audit_service.ACTION_AUTH_REGISTER, "user", user.id,
        ip_address=request.remote_addr,
    )
    tokens = auth_service.issue_tokens(current_app.config["SECRET_KEY"], user)
    return jsonify({
        "organization": {"id": str(organization.id), "name": organization.name, "slug": organization.slug},
        "user": {"id": str(user.id), "email": user.email, "role": user.role},
        **tokens,
    }), 201


@auth_bp.post("/login")
def login():
    body = request.get_json(force=True, silent=True) or {}
    try:
        user = auth_service.authenticate(body.get("email", ""), body.get("password", ""))
    except auth_service.AuthError:
        audit_service.record_event(
            None, None, audit_service.ACTION_AUTH_LOGIN_FAILED, "user",
            metadata={"email": body.get("email", "")}, ip_address=request.remote_addr,
        )
        raise
    audit_service.record_event(
        user.organization_id, user.id, audit_service.ACTION_AUTH_LOGIN, "user", user.id,
        ip_address=request.remote_addr,
    )
    tokens = auth_service.issue_tokens(current_app.config["SECRET_KEY"], user)
    return jsonify({"user": {"id": str(user.id), "email": user.email, "role": user.role}, **tokens})


@auth_bp.get("/me")
@login_required
def me():
    user = g.current_user
    return jsonify({
        "id": str(user.id), "email": user.email, "full_name": user.full_name,
        "role": user.role, "organization_id": str(user.organization_id),
    })
