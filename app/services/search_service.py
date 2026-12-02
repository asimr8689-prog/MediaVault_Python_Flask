"""Search, filtering, sorting and pagination over assets.

The filter-building logic is split out as `build_asset_filters`, a
pure function over a SQLAlchemy query plus a plain dict of params, so
the *decision* of which filters to apply can be unit tested against a
fake/mock query object without a real database.
"""
from __future__ import annotations

from app.utils.validators import clamp_pagination

ALLOWED_SORT_FIELDS = {"created_at", "filename", "size_bytes", "updated_at"}


def normalize_sort(sort_by: str | None, sort_dir: str | None) -> tuple[str, str]:
    sort_by = sort_by if sort_by in ALLOWED_SORT_FIELDS else "created_at"
    sort_dir = "asc" if (sort_dir or "").lower() == "asc" else "desc"
    return sort_by, sort_dir


def build_asset_filters(query, organization_id, params: dict):
    """Apply (filename/type/tag/metadata/folder) filters and
    include-deleted toggling to `query`, in the order that lets the
    database use the organization_id index first.
    """
    from app.models.asset import Asset
    from app.models.tag import Tag

    query = query.filter(Asset.organization_id == organization_id)

    if not params.get("include_deleted"):
        query = query.filter(Asset.deleted_at.is_(None))

    if params.get("filename"):
        query = query.filter(Asset.filename.ilike(f"%{params['filename']}%"))

    if params.get("extension"):
        query = query.filter(Asset.extension == params["extension"].lower().lstrip("."))

    if params.get("mime_type"):
        query = query.filter(Asset.mime_type == params["mime_type"])

    if params.get("folder_id"):
        query = query.filter(Asset.folder_id == params["folder_id"])

    if params.get("tag"):
        query = query.join(Asset.tags).filter(Tag.name == params["tag"])

    if params.get("min_size_bytes") is not None:
        query = query.filter(Asset.size_bytes >= params["min_size_bytes"])
    if params.get("max_size_bytes") is not None:
        query = query.filter(Asset.size_bytes <= params["max_size_bytes"])

    sort_by, sort_dir = normalize_sort(params.get("sort_by"), params.get("sort_dir"))
    column = getattr(Asset, sort_by)
    query = query.order_by(column.asc() if sort_dir == "asc" else column.desc())

    return query


def paginate(query, page: int | None, per_page: int | None):
    page, per_page = clamp_pagination(page, per_page)
    total = query.count()
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    return {
        "items": items,
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": (total + per_page - 1) // per_page if per_page else 0,
    }
