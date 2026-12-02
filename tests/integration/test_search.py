"""Requires Flask-SQLAlchemy/SQLAlchemy/psycopg2 + PostgreSQL — see conftest.py."""
import io

from tests.integration.conftest import auth_headers


def _upload(client, headers, filename, content=b"data"):
    return client.post(
        "/api/v1/assets", data={"file": (io.BytesIO(content), filename)},
        content_type="multipart/form-data", headers=headers,
    )


def test_search_by_filename(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    _upload(client, headers, "report-final.pdf")
    _upload(client, headers, "vacation-photo.jpg")

    resp = client.get("/api/v1/search/assets?filename=report", headers=headers)
    body = resp.get_json()
    assert body["total"] == 1
    assert body["items"][0]["filename"] == "report-final.pdf"


def test_search_by_extension(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    _upload(client, headers, "a.pdf")
    _upload(client, headers, "b.jpg")
    resp = client.get("/api/v1/search/assets?extension=pdf", headers=headers)
    assert resp.get_json()["total"] == 1


def test_pagination(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    for i in range(5):
        _upload(client, headers, f"file{i}.txt", content=f"content-{i}".encode())
    resp = client.get("/api/v1/search/assets?page=1&per_page=2", headers=headers)
    body = resp.get_json()
    assert len(body["items"]) == 2
    assert body["total"] == 5
    assert body["total_pages"] == 3


def test_sort_by_size(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    _upload(client, headers, "small.txt", content=b"a")
    _upload(client, headers, "large.txt", content=b"a" * 1000)
    resp = client.get("/api/v1/search/assets?sort_by=size_bytes&sort_dir=desc", headers=headers)
    items = resp.get_json()["items"]
    assert items[0]["filename"] == "large.txt"


def test_deleted_excluded_by_default(client, app, editor_user):
    headers = auth_headers(app, editor_user)
    upload = _upload(client, headers, "to-delete.txt")
    asset_id = upload.get_json()["id"]
    client.delete(f"/api/v1/assets/{asset_id}", headers=headers)

    default_resp = client.get("/api/v1/search/assets", headers=headers)
    assert default_resp.get_json()["total"] == 0

    include_deleted_resp = client.get("/api/v1/search/assets?include_deleted=true", headers=headers)
    assert include_deleted_resp.get_json()["total"] == 1
