"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py."""


def test_register_creates_org_and_admin(client):
    resp = client.post("/api/v1/auth/register", json={
        "organization_name": "Acme", "organization_slug": "acme",
        "email": "founder@acme.com", "password": "Password123", "full_name": "Founder",
    })
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["user"]["role"] == "administrator"
    assert "access_token" in body


def test_register_rejects_duplicate_email(client):
    payload = {
        "organization_name": "Acme", "organization_slug": "acme1",
        "email": "dup@acme.com", "password": "Password123", "full_name": "F",
    }
    client.post("/api/v1/auth/register", json=payload)
    payload["organization_slug"] = "acme2"
    resp = client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 409


def test_register_rejects_weak_password(client):
    resp = client.post("/api/v1/auth/register", json={
        "organization_name": "Acme", "organization_slug": "acme3",
        "email": "weak@acme.com", "password": "weak", "full_name": "F",
    })
    assert resp.status_code == 400


def test_login_success(client):
    client.post("/api/v1/auth/register", json={
        "organization_name": "Acme", "organization_slug": "acme4",
        "email": "login@acme.com", "password": "Password123", "full_name": "F",
    })
    resp = client.post("/api/v1/auth/login", json={"email": "login@acme.com", "password": "Password123"})
    assert resp.status_code == 200
    assert "access_token" in resp.get_json()


def test_login_wrong_password(client):
    client.post("/api/v1/auth/register", json={
        "organization_name": "Acme", "organization_slug": "acme5",
        "email": "wrongpw@acme.com", "password": "Password123", "full_name": "F",
    })
    resp = client.post("/api/v1/auth/login", json={"email": "wrongpw@acme.com", "password": "nope12345"})
    assert resp.status_code == 401


def test_me_requires_auth(client):
    resp = client.get("/api/v1/auth/me")
    assert resp.status_code == 401


def test_me_returns_current_user(client, app, admin_user):
    from tests.integration.conftest import auth_headers
    resp = client.get("/api/v1/auth/me", headers=auth_headers(app, admin_user))
    assert resp.status_code == 200
    assert resp.get_json()["email"] == admin_user.email
