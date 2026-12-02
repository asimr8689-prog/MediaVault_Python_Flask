import time

import pytest

from app.services.storage.base import ObjectNotFoundError, StorageError
from app.services.storage.local_storage import LocalStorageBackend


@pytest.fixture
def backend(tmp_path):
    return LocalStorageBackend(root_dir=str(tmp_path / "storage"), signing_secret="test-secret")


def test_put_and_get_object_roundtrip(backend):
    backend.put_object("orgs/org1/assets/a.txt", b"hello world")
    assert backend.get_object("orgs/org1/assets/a.txt") == b"hello world"


def test_get_missing_object_raises(backend):
    with pytest.raises(ObjectNotFoundError):
        backend.get_object("does/not/exist.bin")


def test_object_exists(backend):
    assert backend.object_exists("foo.bin") is False
    backend.put_object("foo.bin", b"data")
    assert backend.object_exists("foo.bin") is True


def test_delete_object_idempotent(backend):
    backend.put_object("to-delete.bin", b"data")
    backend.delete_object("to-delete.bin")
    assert backend.object_exists("to-delete.bin") is False
    backend.delete_object("to-delete.bin")  # deleting again must not raise


def test_object_size(backend):
    backend.put_object("sized.bin", b"0123456789")
    assert backend.object_size("sized.bin") == 10


def test_object_size_missing_raises(backend):
    with pytest.raises(ObjectNotFoundError):
        backend.object_size("missing.bin")


def test_overwrite_replaces_content(backend):
    backend.put_object("overwrite.bin", b"first")
    backend.put_object("overwrite.bin", b"second-and-longer")
    assert backend.get_object("overwrite.bin") == b"second-and-longer"


def test_path_traversal_is_blocked(backend):
    with pytest.raises(StorageError):
        backend.put_object("../escape.bin", b"data")
    with pytest.raises(StorageError):
        backend.get_object("../../etc/passwd")


def test_presigned_url_signature_roundtrip(backend):
    url = backend.generate_presigned_url("orgs/org1/assets/a.txt", expires_in_seconds=60)
    assert "signature=" in url and "expires=" in url

    query = url.split("?", 1)[1]
    params = dict(p.split("=") for p in query.split("&"))
    assert backend.verify_signed_url("orgs/org1/assets/a.txt", int(params["expires"]), params["signature"]) is True


def test_presigned_url_rejects_tampered_signature(backend):
    url = backend.generate_presigned_url("key.bin", expires_in_seconds=60)
    query = url.split("?", 1)[1]
    params = dict(p.split("=") for p in query.split("&"))
    assert backend.verify_signed_url("key.bin", int(params["expires"]), "tampered" + params["signature"]) is False


def test_presigned_url_rejects_after_expiry(backend):
    assert backend.verify_signed_url("key.bin", int(time.time()) - 5, "irrelevant") is False
