"""Data-access layer for Asset. Routes/services call this instead of
building ad-hoc queries, so query shape changes (e.g. adding an index
hint, changing default ordering) happen in one place.
"""
from __future__ import annotations

from app.extensions import db
from app.models.asset import Asset


def get_by_id(asset_id):
    return Asset.query.get(asset_id)


def get_active_by_checksum(organization_id, checksum: str):
    return (
        Asset.query.filter_by(organization_id=organization_id, checksum_sha256=checksum)
        .filter(Asset.deleted_at.is_(None))
        .first()
    )


def list_by_folder(organization_id, folder_id):
    return (
        Asset.query.filter_by(organization_id=organization_id, folder_id=folder_id)
        .filter(Asset.deleted_at.is_(None))
        .all()
    )


def count_active(organization_id) -> int:
    return (
        Asset.query.filter_by(organization_id=organization_id)
        .filter(Asset.deleted_at.is_(None))
        .count()
    )


def save(asset: Asset) -> Asset:
    db.session.add(asset)
    db.session.commit()
    return asset
