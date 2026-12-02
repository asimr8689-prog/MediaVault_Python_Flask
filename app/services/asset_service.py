"""Asset upload, metadata update, soft-delete/restore, and bulk operations."""
from __future__ import annotations

from datetime import UTC, datetime

from app.extensions import db
from app.models.asset import Asset
from app.services import storage_quota_service
from app.services.storage.base import StorageBackend
from app.utils.checksums import sha256_of_stream
from app.utils.tokens import generate_storage_key
from app.utils.validators import MAX_FILE_SIZE_BYTES, get_extension, sanitize_filename, validate_upload


class AssetServiceError(Exception):
    pass


class AssetNotFoundError(AssetServiceError):
    pass


class CrossOrganizationAccessError(AssetServiceError):
    """Raised whenever a lookup resolves an asset outside the caller's organization.

    This is the single enforcement point for workspace isolation on the
    read/write path; every route handler goes through get_asset_or_404
    rather than querying Asset.query directly.
    """


def get_asset_or_404(asset_id, organization_id) -> Asset:
    asset = Asset.query.get(asset_id)
    if asset is None:
        raise AssetNotFoundError(str(asset_id))
    if str(asset.organization_id) != str(organization_id):
        # Deliberately indistinguishable from "not found" to the caller —
        # see api/errors.py, which maps both to a 404.
        raise CrossOrganizationAccessError(str(asset_id))
    return asset


def upload_asset(storage: StorageBackend, organization, uploaded_by_id, file_stream,
                  original_filename: str, mime_type: str, size_bytes: int,
                  folder_id=None, max_bytes: int = MAX_FILE_SIZE_BYTES) -> Asset:
    """Validate, checksum, store, and record a new asset.

    Duplicate detection is checksum-based (SHA-256 of the full content):
    if a non-deleted asset in the same organization already has this
    checksum, the new asset is still created (so the upload never silently
    fails) but flagged via is_duplicate_of_id so the UI/API can surface it.
    """
    validate_upload(original_filename, mime_type, size_bytes, max_bytes)
    storage_quota_service.assert_within_quota(organization, size_bytes)

    checksum = sha256_of_stream(file_stream)
    duplicate = (
        Asset.query.filter_by(organization_id=organization.id, checksum_sha256=checksum)
        .filter(Asset.deleted_at.is_(None))
        .first()
    )

    import uuid
    asset_uuid = uuid.uuid4()
    extension = get_extension(original_filename)
    storage_key = generate_storage_key(str(organization.id), str(asset_uuid), extension)

    data = file_stream.read()
    storage.put_object(storage_key, data, content_type=mime_type)

    asset = Asset(
        id=asset_uuid,
        organization_id=organization.id,
        folder_id=folder_id,
        uploaded_by_id=uploaded_by_id,
        filename=sanitize_filename(original_filename),
        original_filename=original_filename,
        extension=extension,
        mime_type=mime_type,
        storage_key=storage_key,
        size_bytes=size_bytes,
        checksum_sha256=checksum,
        processing_status="pending",
        is_duplicate_of_id=duplicate.id if duplicate else None,
    )
    db.session.add(asset)
    storage_quota_service.apply_delta(organization, size_bytes)
    db.session.commit()
    return asset


def update_metadata(asset: Asset, filename: str | None = None, folder_id=None,
                     tags: list | None = None) -> Asset:
    if filename is not None:
        asset.filename = sanitize_filename(filename)
    if folder_id is not None:
        asset.folder_id = folder_id
    if tags is not None:
        asset.tags = tags
    db.session.add(asset)
    db.session.commit()
    return asset


def soft_delete(asset: Asset) -> Asset:
    asset.deleted_at = datetime.now(UTC)
    db.session.add(asset)
    db.session.commit()
    return asset


def restore(asset: Asset) -> Asset:
    asset.deleted_at = None
    db.session.add(asset)
    db.session.commit()
    return asset


def permanently_delete(storage: StorageBackend, organization, asset: Asset) -> None:
    """Remove the object (and any thumbnails) from storage, release the
    quota it held, then delete the row. Only called by a scheduled
    purge job on assets that have been soft-deleted past a retention
    window, never directly from a user-facing endpoint.
    """
    storage.delete_object(asset.storage_key)
    for key in (asset.thumbnail_keys or {}).values():
        storage.delete_object(key)
    storage_quota_service.apply_delta(organization, -asset.size_bytes)
    db.session.delete(asset)
    db.session.commit()


def bulk_soft_delete(asset_ids: list, organization_id) -> list:
    assets = [get_asset_or_404(aid, organization_id) for aid in asset_ids]
    for asset in assets:
        asset.deleted_at = datetime.now(UTC)
        db.session.add(asset)
    db.session.commit()
    return assets


def bulk_move(asset_ids: list, organization_id, folder_id) -> list:
    assets = [get_asset_or_404(aid, organization_id) for aid in asset_ids]
    for asset in assets:
        asset.folder_id = folder_id
        db.session.add(asset)
    db.session.commit()
    return assets
