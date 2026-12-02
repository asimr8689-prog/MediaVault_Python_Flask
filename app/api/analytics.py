"""Audit log, storage usage and asset-type distribution reporting, plus CSV export."""
from __future__ import annotations

import csv
import io

from flask import Blueprint, Response, g, jsonify, request
from sqlalchemy import func

from app.api.auth_decorators import login_required, permission_required
from app.models.asset import Asset
from app.models.audit_log import AuditLog
from app.models.organization import Organization
from app.services.storage_quota_service import remaining_bytes, usage_percentage

analytics_bp = Blueprint("analytics", __name__, url_prefix="/api/v1/analytics")


@analytics_bp.get("/storage")
@login_required
def storage_report():
    org = Organization.query.get(g.current_user.organization_id)
    return jsonify({
        "used_bytes": org.storage_used_bytes,
        "limit_bytes": org.storage_limit_bytes,
        "remaining_bytes": remaining_bytes(org.storage_used_bytes, org.storage_limit_bytes),
        "usage_percentage": usage_percentage(org.storage_used_bytes, org.storage_limit_bytes),
    })


@analytics_bp.get("/asset-distribution")
@login_required
def asset_distribution():
    rows = (
        Asset.query.with_entities(Asset.extension, func.count(Asset.id), func.sum(Asset.size_bytes))
        .filter(Asset.organization_id == g.current_user.organization_id, Asset.deleted_at.is_(None))
        .group_by(Asset.extension)
        .all()
    )
    return jsonify([
        {"extension": ext, "count": count, "total_size_bytes": int(total or 0)}
        for ext, count, total in rows
    ])


@analytics_bp.get("/audit-log")
@login_required
@permission_required("org:view_audit_log")
def audit_log():
    query = AuditLog.query.filter_by(organization_id=g.current_user.organization_id)
    if request.args.get("action"):
        query = query.filter_by(action=request.args["action"])
    entries = query.order_by(AuditLog.created_at.desc()).limit(500).all()
    return jsonify([
        {
            "id": str(e.id), "action": e.action, "resource_type": e.resource_type,
            "resource_id": e.resource_id, "user_id": str(e.user_id) if e.user_id else None,
            "ip_address": e.ip_address, "created_at": e.created_at.isoformat(),
        }
        for e in entries
    ])


@analytics_bp.get("/export/assets.csv")
@login_required
@permission_required("org:view_analytics")
def export_assets_csv():
    assets = (
        Asset.query.filter_by(organization_id=g.current_user.organization_id)
        .filter(Asset.deleted_at.is_(None))
        .all()
    )
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "filename", "extension", "mime_type", "size_bytes", "checksum_sha256", "created_at"])
    for a in assets:
        writer.writerow([str(a.id), a.filename, a.extension, a.mime_type, a.size_bytes,
                          a.checksum_sha256, a.created_at.isoformat()])
    return Response(
        buffer.getvalue(), mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=assets_export.csv"},
    )
