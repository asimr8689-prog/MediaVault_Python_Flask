"""Shared fixtures for the integration test suite.

These tests require Flask-SQLAlchemy, SQLAlchemy, psycopg2 and a
reachable PostgreSQL server. In the sandbox this project was built in,
none of the first three packages could be installed (no network
access to PyPI), so this fixture module fails to import and every
test in tests/integration/ is collected as a skip rather than an
error — see PROJECT_REPORT.md for what was verified instead (the
schema was applied directly via psql, see migrations/schema.sql and
sample_output/).
"""
import pytest

pytest.importorskip("flask_sqlalchemy", reason="Flask-SQLAlchemy not installed in this environment")

import uuid

from app import create_app
from app.extensions import db
from app.models import Organization, User
from app.services.rbac import Role
from app.utils.security import hash_password


@pytest.fixture
def app():
    application = create_app("testing")
    with application.app_context():
        db.create_all()
        yield application
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def organization(app):
    org = Organization(name="Test Org", slug=f"test-org-{uuid.uuid4().hex[:8]}")
    db.session.add(org)
    db.session.commit()
    return org


def make_user(organization, email, role, password="Password123"):
    user = User(
        organization_id=organization.id, email=email, password_hash=hash_password(password),
        full_name="Test User", role=role,
    )
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def admin_user(organization):
    return make_user(organization, "admin@test.com", Role.ADMINISTRATOR.value)


@pytest.fixture
def editor_user(organization):
    return make_user(organization, "editor@test.com", Role.EDITOR.value)


@pytest.fixture
def viewer_user(organization):
    return make_user(organization, "viewer@test.com", Role.VIEWER.value)


def auth_headers(app, user):
    from app.utils.security import issue_access_token
    token = issue_access_token(app.config["SECRET_KEY"], str(user.id), str(user.organization_id), user.role)
    return {"Authorization": f"Bearer {token}"}
