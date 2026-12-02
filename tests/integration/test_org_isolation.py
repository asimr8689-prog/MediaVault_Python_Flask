"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py.

Covers the single most important security property of a multi-tenant
system: a user in one organization must never be able to read, modify
or delete another organization's assets, even when they know (or
guess) the asset's id.
"""
import io
import uuid

from app.extensions import db
from app.models import Organization
from app.services.rbac import Role
from tests.integration.conftest import auth_headers, make_user


def _second_org_editor(app):
    org = Organization(name="Other Org", slug=f"other-org-{uuid.uuid4().hex[:8]}")
    db.session.add(org)
    db.session.commit()
    return make_user(org, "editor@other.com", Role.EDITOR.value)


def test_cross_org_get_returns_404_not_403(client, app, editor_user):
    other_editor = _second_org_editor(app)

    upload = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"org1 secret"), "secret.jpg")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    asset_id = upload.get_json()["id"]

    resp = client.get(f"/api/v1/assets/{asset_id}", headers=auth_headers(app, other_editor))
    assert resp.status_code == 404  # never 403 — existence itself is not confirmed


def test_cross_org_download_blocked(client, app, editor_user):
    other_editor = _second_org_editor(app)
    upload = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"org1 file"), "f.jpg")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    asset_id = upload.get_json()["id"]
    resp = client.get(f"/api/v1/assets/{asset_id}/download", headers=auth_headers(app, other_editor))
    assert resp.status_code == 404


def test_cross_org_delete_blocked(client, app, editor_user):
    other_editor = _second_org_editor(app)
    upload = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"org1 file 2"), "g.jpg")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    asset_id = upload.get_json()["id"]
    resp = client.delete(f"/api/v1/assets/{asset_id}", headers=auth_headers(app, other_editor))
    assert resp.status_code == 404


def test_search_only_returns_own_organization_assets(client, app, editor_user):
    other_editor = _second_org_editor(app)
    client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"org1 only"), "mine.jpg")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    resp = client.get("/api/v1/search/assets", headers=auth_headers(app, other_editor))
    assert resp.status_code == 200
    assert resp.get_json()["total"] == 0


def test_storage_usage_is_tracked_per_organization(client, app, editor_user):
    other_editor = _second_org_editor(app)
    client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"12345678901234567890"), "sized.jpg")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    own_usage = client.get("/api/v1/analytics/storage", headers=auth_headers(app, editor_user)).get_json()
    other_usage = client.get("/api/v1/analytics/storage", headers=auth_headers(app, other_editor)).get_json()
    assert own_usage["used_bytes"] == 21
    assert other_usage["used_bytes"] == 0
