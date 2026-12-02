from flask import Blueprint, g, jsonify, request

from app.api.auth_decorators import login_required
from app.extensions import db
from app.models.tag import Tag

tags_bp = Blueprint("tags", __name__, url_prefix="/api/v1/tags")


@tags_bp.get("")
@login_required
def list_tags():
    tags = Tag.query.filter_by(organization_id=g.current_user.organization_id).all()
    return jsonify([{"id": str(t.id), "name": t.name} for t in tags])


@tags_bp.post("")
@login_required
def create_tag():
    body = request.get_json(force=True, silent=True) or {}
    name = (body.get("name") or "").strip().lower()
    existing = Tag.query.filter_by(organization_id=g.current_user.organization_id, name=name).first()
    if existing:
        return jsonify({"id": str(existing.id), "name": existing.name}), 200
    tag = Tag(organization_id=g.current_user.organization_id, name=name)
    db.session.add(tag)
    db.session.commit()
    return jsonify({"id": str(tag.id), "name": tag.name}), 201
