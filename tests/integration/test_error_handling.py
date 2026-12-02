"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py.

Confirms every error path returns the single shared JSON envelope shape
({"error": {"code": ..., "message": ...}}) rather than leaking a stack
trace or a framework-default HTML error page.
"""
from tests.integration.conftest import auth_headers


def test_404_envelope_shape(client):
    resp = client.get("/api/v1/does-not-exist")
    assert resp.status_code == 404
    body = resp.get_json()
    assert body["error"]["code"] == "not_found"


def test_405_envelope_shape(client):
    resp = client.delete("/api/v1/auth/login")
    assert resp.status_code == 405
    assert resp.get_json()["error"]["code"] == "method_not_allowed"


def test_validation_error_envelope_shape(client, app, editor_user):
    resp = client.post(
        "/api/v1/assets", data={}, content_type="multipart/form-data",
        headers=auth_headers(app, editor_user),
    )
    assert resp.status_code == 400
    assert resp.get_json()["error"]["code"] == "validation_error"


def test_conflict_envelope_shape(client):
    payload = {
        "organization_name": "X", "organization_slug": "dup-org",
        "email": "dup2@test.com", "password": "Password123", "full_name": "F",
    }
    client.post("/api/v1/auth/register", json=payload)
    payload["organization_slug"] = "dup-org-2"
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 409
    assert resp.get_json()["error"]["code"] == "conflict"


def test_internal_error_never_leaks_traceback(client, app, monkeypatch):
    app.config["TESTING"] = False
    app.config["DEBUG"] = False

    @app.route("/__boom")
    def boom():
        raise RuntimeError("secret internal detail")

    resp = client.get("/__boom")
    assert resp.status_code == 500
    body = resp.get_json()
    assert "secret internal detail" not in str(body)
    assert body["error"]["code"] == "internal_error"
