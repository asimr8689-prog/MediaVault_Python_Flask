"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py."""
import io

from tests.integration.conftest import auth_headers


def test_no_token_returns_401(client):
    resp = client.get("/api/v1/assets/" + "0" * 8 + "-0000-0000-0000-000000000000")
    assert resp.status_code == 401


def test_malformed_token_returns_401(client):
    resp = client.get(
        "/api/v1/auth/me", headers={"Authorization": "Bearer not-a-real-jwt"}
    )
    assert resp.status_code == 401


def test_expired_token_returns_401(app, client, editor_user):
    from app.utils.security import issue_access_token
    expired = issue_access_token(
        app.config["SECRET_KEY"], str(editor_user.id), str(editor_user.organization_id),
        editor_user.role, ttl_minutes=-5,
    )
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
    assert resp.status_code == 401


def test_revoked_api_key_rejected(client, app, admin_user):
    headers = auth_headers(app, admin_user)
    created = client.post("/api/v1/admin/api-keys", json={"name": "ci-key"}, headers=headers).get_json()
    raw_key = created["api_key"]

    ok = client.get("/api/v1/auth/me", headers={"X-API-Key": raw_key})
    assert ok.status_code == 200

    client.delete(f"/api/v1/admin/api-keys/{created['id']}", headers=headers)

    revoked = client.get("/api/v1/auth/me", headers={"X-API-Key": raw_key})
    assert revoked.status_code == 401


def test_viewer_forbidden_from_admin_endpoints(client, app, viewer_user):
    resp = client.get("/api/v1/admin/members", headers=auth_headers(app, viewer_user))
    assert resp.status_code == 403


def test_path_traversal_in_filename_is_sanitized(client, app, editor_user):
    resp = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"data"), "../../etc/passwd.txt")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    assert resp.status_code == 201
    assert "/" not in resp.get_json()["filename"]
    assert ".." not in resp.get_json()["filename"]
