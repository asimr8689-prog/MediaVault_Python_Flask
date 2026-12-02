"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py."""
import io

from tests.integration.conftest import auth_headers


def _upload(client, headers):
    resp = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"shareable content"), "share-me.jpg")},
        content_type="multipart/form-data", headers=headers,
    )
    return resp.get_json()["id"]


def test_create_and_access_share_link(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    asset_id = _upload(client, headers)
    link = client.post(f"/api/v1/assets/{asset_id}/share-links", json={}, headers=headers).get_json()

    access = client.post(f"/api/v1/share/{link['token']}/access", json={})
    assert access.status_code == 200
    assert "download_url" in access.get_json()


def test_password_protected_link_requires_password(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    asset_id = _upload(client, headers)
    link = client.post(
        f"/api/v1/assets/{asset_id}/share-links", json={"password": "letmein1"}, headers=headers
    ).get_json()

    no_password = client.post(f"/api/v1/share/{link['token']}/access", json={})
    assert no_password.status_code == 410

    wrong_password = client.post(f"/api/v1/share/{link['token']}/access", json={"password": "wrong"})
    assert wrong_password.status_code == 410

    correct = client.post(f"/api/v1/share/{link['token']}/access", json={"password": "letmein1"})
    assert correct.status_code == 200


def test_revoked_link_returns_410(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    asset_id = _upload(client, headers)
    link = client.post(f"/api/v1/assets/{asset_id}/share-links", json={}, headers=headers).get_json()

    revoke_resp = client.delete(f"/api/v1/share-links/{link['id']}", headers=headers)
    assert revoke_resp.status_code == 204

    access = client.post(f"/api/v1/share/{link['token']}/access", json={})
    assert access.status_code == 410


def test_view_limit_enforced(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    asset_id = _upload(client, headers)
    link = client.post(
        f"/api/v1/assets/{asset_id}/share-links", json={"max_views": 1}, headers=headers
    ).get_json()

    first = client.post(f"/api/v1/share/{link['token']}/access", json={})
    assert first.status_code == 200
    second = client.post(f"/api/v1/share/{link['token']}/access", json={})
    assert second.status_code == 410


def test_unknown_token_returns_404(client):
    resp = client.post("/api/v1/share/not-a-real-token/access", json={})
    assert resp.status_code == 404
