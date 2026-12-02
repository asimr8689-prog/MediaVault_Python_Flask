from flask import Blueprint, g, jsonify, request

from app.api.auth_decorators import login_required, permission_required
from app.models.folder import Folder
from app.repositories import folder_repository

folders_bp = Blueprint("folders", __name__, url_prefix="/api/v1/folders")


def _serialize(folder: Folder) -> dict:
    return {
        "id": str(folder.id),
        "name": folder.name,
        "parent_id": str(folder.parent_id) if folder.parent_id else None,
        "created_at": folder.created_at.isoformat(),
    }


@folders_bp.get("")
@login_required
def list_folders():
    parent_id = request.args.get("parent_id") or None
    folders = folder_repository.list_by_organization(g.current_user.organization_id, parent_id)
    return jsonify([_serialize(f) for f in folders])


@folders_bp.post("")
@login_required
@permission_required("folder:manage")
def create_folder():
    body = request.get_json(force=True, silent=True) or {}
    folder = Folder(
        organization_id=g.current_user.organization_id,
        parent_id=body.get("parent_id"),
        name=body.get("name", "Untitled"),
    )
    folder_repository.save(folder)
    return jsonify(_serialize(folder)), 201


@folders_bp.patch("/<uuid:folder_id>")
@login_required
@permission_required("folder:manage")
def rename_folder(folder_id):
    folder = folder_repository.get_by_id(folder_id)
    if folder is None or str(folder.organization_id) != str(g.current_user.organization_id):
        from app.services.asset_service import AssetNotFoundError
        raise AssetNotFoundError(str(folder_id))
    body = request.get_json(force=True, silent=True) or {}
    if "name" in body:
        folder.name = body["name"]
    if "parent_id" in body:
        folder.parent_id = body["parent_id"]
    folder_repository.save(folder)
    return jsonify(_serialize(folder))


@folders_bp.delete("/<uuid:folder_id>")
@login_required
@permission_required("folder:manage")
def delete_folder(folder_id):
    folder = folder_repository.get_by_id(folder_id)
    if folder is None or str(folder.organization_id) != str(g.current_user.organization_id):
        from app.services.asset_service import AssetNotFoundError
        raise AssetNotFoundError(str(folder_id))
    folder_repository.delete(folder)
    return "", 204
