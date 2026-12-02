"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py."""
import io

from app.extensions import db
from tests.integration.conftest import auth_headers


def test_upload_blocked_once_quota_exceeded(client, app, editor_user, organization):
    organization.storage_limit_bytes = 10
    db.session.add(organization)
    db.session.commit()

    resp = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"this is more than ten bytes"), "big.txt")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    assert resp.status_code == 413
    assert resp.get_json()["error"]["code"] == "storage_quota_exceeded"


def test_upload_allowed_within_quota(client, app, editor_user, organization):
    organization.storage_limit_bytes = 1000
    db.session.add(organization)
    db.session.commit()

    resp = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"small"), "small.txt")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    assert resp.status_code == 201


def test_oversized_single_file_rejected_before_quota_check(client, app, editor_user):
    big_content = b"x" * (app.config["MAX_UPLOAD_SIZE_BYTES"] + 1)
    resp = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(big_content), "huge.bin")},
        content_type="multipart/form-data", headers=auth_headers(app, editor_user),
    )
    assert resp.status_code in (400, 413)
