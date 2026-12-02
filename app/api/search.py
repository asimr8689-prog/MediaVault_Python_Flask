from flask import Blueprint, g, jsonify, request

from app.api.assets import _serialize
from app.api.auth_decorators import login_required
from app.models.asset import Asset
from app.services.search_service import build_asset_filters, paginate

search_bp = Blueprint("search", __name__, url_prefix="/api/v1/search")


@search_bp.get("/assets")
@login_required
def search_assets():
    params = {
        "filename": request.args.get("filename"),
        "extension": request.args.get("extension"),
        "mime_type": request.args.get("mime_type"),
        "folder_id": request.args.get("folder_id"),
        "tag": request.args.get("tag"),
        "min_size_bytes": request.args.get("min_size_bytes", type=int),
        "max_size_bytes": request.args.get("max_size_bytes", type=int),
        "include_deleted": request.args.get("include_deleted", "false").lower() == "true",
        "sort_by": request.args.get("sort_by"),
        "sort_dir": request.args.get("sort_dir"),
    }
    query = build_asset_filters(Asset.query, g.current_user.organization_id, params)
    result = paginate(query, request.args.get("page", type=int), request.args.get("per_page", type=int))
    result["items"] = [_serialize(a) for a in result["items"]]
    return jsonify(result)
