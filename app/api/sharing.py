from flask import Blueprint, current_app, g, jsonify, request

from app.api.auth_decorators import login_required, permission_required
from app.services import asset_service, audit_service, sharing_service
from app.services.storage import get_storage_backend

sharing_bp = Blueprint("sharing", __name__, url_prefix="/api/v1")


def _serialize_link(link) -> dict:
    return {
        "id": str(link.id),
        "asset_id": str(link.asset_id),
        "token": link.token,
        "url": f"/share/{link.token}",
        "has_password": link.password_hash is not None,
        "allow_download": link.allow_download,
        "max_views": link.max_views,
        "view_count": link.view_count,
        "expires_at": link.expires_at.isoformat() if link.expires_at else None,
        "is_revoked": link.is_revoked,
        "created_at": link.created_at.isoformat(),
    }


@sharing_bp.post("/assets/<uuid:asset_id>/share-links")
@login_required
@permission_required("share:create")
def create_share_link(asset_id):
    asset = asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)
    body = request.get_json(force=True, silent=True) or {}
    link = sharing_service.create_share_link(
        asset_id=asset.id,
        created_by_id=g.current_user.id,
        ttl_hours=body.get("ttl_hours", current_app.config["SHARE_LINK_DEFAULT_TTL_HOURS"]),
        password=body.get("password"),
        allow_download=body.get("allow_download", True),
        max_views=body.get("max_views"),
    )
    audit_service.record_event(
        asset.organization_id, g.current_user.id, audit_service.ACTION_SHARE_CREATE, "share_link", link.id,
        ip_address=request.remote_addr,
    )
    return jsonify(_serialize_link(link)), 201


@sharing_bp.get("/assets/<uuid:asset_id>/share-links")
@login_required
@permission_required("share:create")
def list_share_links(asset_id):
    from app.repositories import share_repository
    asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)  # enforce org scope
    links = share_repository.list_by_asset(asset_id)
    return jsonify([_serialize_link(link) for link in links])


@sharing_bp.delete("/share-links/<uuid:link_id>")
@login_required
@permission_required("share:revoke")
def revoke_share_link(link_id):
    from app.models.share_link import ShareLink
    link = ShareLink.query.get(link_id)
    if link is None:
        from app.services.asset_service import AssetNotFoundError
        raise AssetNotFoundError(str(link_id))
    asset = asset_service.get_asset_or_404(link.asset_id, g.current_user.organization_id)
    sharing_service.revoke_share_link(link)
    audit_service.record_event(
        asset.organization_id, g.current_user.id, audit_service.ACTION_SHARE_REVOKE, "share_link", link.id,
        ip_address=request.remote_addr,
    )
    return "", 204


@sharing_bp.post("/share/<token>/access")
def access_shared_asset(token):
    """Public endpoint (no login_required): anyone with the token (and the
    password, if one was set) can view/download via this route.
    """
    from app.models.asset import Asset
    from app.repositories import share_repository

    link = share_repository.get_by_token(token)
    if link is None:
        from app.services.asset_service import AssetNotFoundError
        raise AssetNotFoundError(token)

    body = request.get_json(force=True, silent=True) or {}
    sharing_service.validate_access(link, body.get("password"))
    sharing_service.register_view(link)

    asset = Asset.query.get(link.asset_id)
    audit_service.record_event(
        asset.organization_id, None, audit_service.ACTION_SHARE_ACCESS, "share_link", link.id,
        ip_address=request.remote_addr,
    )

    response = {
        "asset": {
            "filename": asset.filename, "mime_type": asset.mime_type, "size_bytes": asset.size_bytes,
        },
    }
    if link.allow_download:
        storage = get_storage_backend(current_app.config)
        response["download_url"] = storage.generate_presigned_url(asset.storage_key)
    return jsonify(response)
