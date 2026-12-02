"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py."""
import io

from tests.integration.conftest import auth_headers


def test_upload_asset_requires_editor_or_admin(client, app, viewer_user):
    data = {"file": (io.BytesIO(b"fake image data"), "photo.jpg")}
    resp = client.post(
        "/api/v1/assets", data=data, content_type="multipart/form-data",
        headers=auth_headers(app, viewer_user),
    )
    assert resp.status_code == 403


def test_upload_asset_success(client, app, editor_user):
    data = {"file": (io.BytesIO(b"fake image data"), "photo.jpg")}
    resp = client.post(
        "/api/v1/assets", data=data, content_type="multipart/form-data",
        headers=auth_headers(app, editor_user),
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["filename"] == "photo.jpg"
    assert body["processing_status"] in ("pending", "ready")


def test_upload_rejects_disallowed_extension(client, app, editor_user):
    data = {"file": (io.BytesIO(b"MZ fake exe"), "virus.exe")}
    resp = client.post(
        "/api/v1/assets", data=data, content_type="multipart/form-data",
        headers=auth_headers(app, editor_user),
    )
    assert resp.status_code == 400


def test_duplicate_upload_is_flagged(client, app, editor_user):
    content = b"identical content for dedup test"
    headers = auth_headers(app, editor_user)
    first = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(content), "a.jpg")},
        content_type="multipart/form-data", headers=headers,
    )
    second = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(content), "b.jpg")},
        content_type="multipart/form-data", headers=headers,
    )
    assert first.get_json()["is_duplicate"] is False
    assert second.get_json()["is_duplicate"] is True


def test_get_asset_not_found(client, app, editor_user):
    import uuid
    resp = client.get(f"/api/v1/assets/{uuid.uuid4()}", headers=auth_headers(app, editor_user))
    assert resp.status_code == 404


def test_soft_delete_and_restore(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    upload = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"content"), "c.jpg")},
        content_type="multipart/form-data", headers=headers,
    )
    asset_id = upload.get_json()["id"]

    delete_resp = client.delete(f"/api/v1/assets/{asset_id}", headers=headers)
    assert delete_resp.status_code == 204

    get_resp = client.get(f"/api/v1/assets/{asset_id}", headers=headers)
    assert get_resp.get_json()["is_deleted"] is True

    restore_resp = client.post(f"/api/v1/assets/{asset_id}/restore", headers=headers)
    assert restore_resp.get_json()["is_deleted"] is False


def test_viewer_cannot_delete_asset(client, app, editor_user, viewer_user):
    headers_editor = auth_headers(app, editor_user)
    upload = client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(b"content2"), "d.jpg")},
        content_type="multipart/form-data", headers=headers_editor,
    )
    asset_id = upload.get_json()["id"]
    resp = client.delete(f"/api/v1/assets/{asset_id}", headers=auth_headers(app, viewer_user))
    assert resp.status_code == 403
