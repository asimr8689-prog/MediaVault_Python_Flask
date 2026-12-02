from flask import Blueprint, current_app, g, jsonify, request

from app.api.auth_decorators import login_required, permission_required
from app.jobs.queue import DuplicateJobError, enqueue_job
from app.jobs.tasks import generate_thumbnails_task
from app.models.organization import Organization
from app.services import asset_service, audit_service
from app.services.storage import get_storage_backend

assets_bp = Blueprint("assets", __name__, url_prefix="/api/v1/assets")


def _serialize(asset) -> dict:
    return {
        "id": str(asset.id),
        "filename": asset.filename,
        "original_filename": asset.original_filename,
        "extension": asset.extension,
        "mime_type": asset.mime_type,
        "size_bytes": asset.size_bytes,
        "checksum_sha256": asset.checksum_sha256,
        "width": asset.width,
        "height": asset.height,
        "folder_id": str(asset.folder_id) if asset.folder_id else None,
        "tags": [t.name for t in asset.tags],
        "processing_status": asset.processing_status,
        "is_duplicate": asset.is_duplicate_of_id is not None,
        "is_deleted": asset.is_deleted,
        "created_at": asset.created_at.isoformat(),
        "updated_at": asset.updated_at.isoformat(),
    }


@assets_bp.post("")
@login_required
@permission_required("asset:upload")
def upload():
    if "file" not in request.files:
        from app.utils.validators import ValidationError
        raise ValidationError("No file part named 'file' in the request.")

    upload_file = request.files["file"]
    organization = Organization.query.get(g.current_user.organization_id)
    storage = get_storage_backend(current_app.config)

    asset = asset_service.upload_asset(
        storage=storage,
        organization=organization,
        uploaded_by_id=g.current_user.id,
        file_stream=upload_file.stream,
        original_filename=upload_file.filename,
        mime_type=upload_file.mimetype,
        size_bytes=request.content_length or 0,
        folder_id=request.form.get("folder_id") or None,
        max_bytes=current_app.config["MAX_UPLOAD_SIZE_BYTES"],
    )
    audit_service.record_event(
        organization.id, g.current_user.id, audit_service.ACTION_ASSET_UPLOAD, "asset", asset.id,
        ip_address=request.remote_addr,
    )
    try:
        enqueue_job(
            current_app.extensions["rq_queue"], "thumbnail", organization.id, asset.id,
            generate_thumbnails_task, dict(current_app.config),
        )
    except DuplicateJobError:
        pass  # a job is already in flight for this asset; not an error for the caller
    return jsonify(_serialize(asset)), 201


@assets_bp.post("/bulk-upload")
@login_required
@permission_required("asset:upload")
def bulk_upload():
    organization = Organization.query.get(g.current_user.organization_id)
    storage = get_storage_backend(current_app.config)
    results, errors = [], []
    for upload_file in request.files.getlist("files"):
        try:
            data = upload_file.read()
            upload_file.stream.seek(0)
            asset = asset_service.upload_asset(
                storage=storage, organization=organization, uploaded_by_id=g.current_user.id,
                file_stream=upload_file.stream, original_filename=upload_file.filename,
                mime_type=upload_file.mimetype, size_bytes=len(data),
                max_bytes=current_app.config["MAX_UPLOAD_SIZE_BYTES"],
            )
            results.append(_serialize(asset))
        except Exception as exc:  # noqa: BLE001 - one bad file must not abort the whole batch
            errors.append({"filename": upload_file.filename, "error": str(exc)})
    return jsonify({"uploaded": results, "errors": errors}), 207 if errors else 201


@assets_bp.get("/<uuid:asset_id>")
@login_required
@permission_required("asset:view")
def get_asset(asset_id):
    asset = asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)
    return jsonify(_serialize(asset))


@assets_bp.get("/<uuid:asset_id>/download")
@login_required
@permission_required("asset:download")
def download_asset(asset_id):
    asset = asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)
    storage = get_storage_backend(current_app.config)
    url = storage.generate_presigned_url(asset.storage_key)
    audit_service.record_event(
        asset.organization_id, g.current_user.id, audit_service.ACTION_ASSET_DOWNLOAD, "asset", asset.id,
        ip_address=request.remote_addr,
    )
    return jsonify({"download_url": url})


@assets_bp.patch("/<uuid:asset_id>")
@login_required
@permission_required("asset:update")
def update_asset(asset_id):
    asset = asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)
    body = request.get_json(force=True, silent=True) or {}
    asset = asset_service.update_metadata(
        asset, filename=body.get("filename"), folder_id=body.get("folder_id"),
    )
    audit_service.record_event(
        asset.organization_id, g.current_user.id, audit_service.ACTION_ASSET_UPDATE, "asset", asset.id,
        ip_address=request.remote_addr,
    )
    return jsonify(_serialize(asset))


@assets_bp.delete("/<uuid:asset_id>")
@login_required
@permission_required("asset:delete")
def delete_asset(asset_id):
    asset = asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)
    asset_service.soft_delete(asset)
    audit_service.record_event(
        asset.organization_id, g.current_user.id, audit_service.ACTION_ASSET_DELETE, "asset", asset.id,
        ip_address=request.remote_addr,
    )
    return "", 204


@assets_bp.post("/<uuid:asset_id>/restore")
@login_required
@permission_required("asset:restore")
def restore_asset(asset_id):
    asset = asset_service.get_asset_or_404(asset_id, g.current_user.organization_id)
    asset_service.restore(asset)
    audit_service.record_event(
        asset.organization_id, g.current_user.id, audit_service.ACTION_ASSET_RESTORE, "asset", asset.id,
        ip_address=request.remote_addr,
    )
    return jsonify(_serialize(asset))


@assets_bp.post("/bulk-delete")
@login_required
@permission_required("asset:delete")
def bulk_delete():
    body = request.get_json(force=True, silent=True) or {}
    assets = asset_service.bulk_soft_delete(body.get("asset_ids", []), g.current_user.organization_id)
    return jsonify({"deleted": [str(a.id) for a in assets]})


@assets_bp.post("/bulk-move")
@login_required
@permission_required("asset:update")
def bulk_move():
    body = request.get_json(force=True, silent=True) or {}
    assets = asset_service.bulk_move(
        body.get("asset_ids", []), g.current_user.organization_id, body.get("folder_id")
    )
    return jsonify({"moved": [str(a.id) for a in assets]})
