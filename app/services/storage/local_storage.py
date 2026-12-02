"""Filesystem-backed storage implementation.

This is the backend actually exercised by this project's test suite,
since no MinIO/S3 endpoint is available in a sandboxed build
environment. It implements the exact same interface as
`MinIOStorageBackend`, so switching backends never touches calling
code — only `STORAGE_BACKEND=local` vs `minio` in the environment.

A signed, time-limited download URL is simulated with an HMAC token
appended as a query string and checked by the `/share/download`
route; this mirrors the semantics of an S3 presigned URL without
requiring a real object-storage endpoint.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from pathlib import Path

from app.services.storage.base import ObjectNotFoundError, StorageBackend, StorageError
from app.utils.validators import ValidationError, assert_no_path_traversal


class LocalStorageBackend(StorageBackend):
    def __init__(self, root_dir: str, base_url: str = "http://localhost:5000/files",
                 signing_secret: str = "dev-signing-secret"):
        self.root_dir = Path(root_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        self.base_url = base_url.rstrip("/")
        self.signing_secret = signing_secret

    def _resolve(self, key: str) -> Path:
        # A caller of the StorageBackend interface only needs to catch
        # StorageError, never the validators module's own exception type,
        # so a traversal attempt caught here is re-raised as StorageError.
        try:
            for part in key.split("/"):
                assert_no_path_traversal(part)
        except ValidationError as exc:
            raise StorageError(str(exc)) from exc
        path = (self.root_dir / key).resolve()
        if not str(path).startswith(str(self.root_dir.resolve())):
            raise StorageError("Resolved path escapes storage root.")
        return path

    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        path = self._resolve(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = path.with_suffix(path.suffix + ".tmp")
        with open(tmp_path, "wb") as fh:
            fh.write(data)
        os.replace(tmp_path, path)  # atomic on POSIX: no partial writes visible

    def get_object(self, key: str) -> bytes:
        path = self._resolve(key)
        if not path.exists():
            raise ObjectNotFoundError(key)
        with open(path, "rb") as fh:
            return fh.read()

    def delete_object(self, key: str) -> None:
        path = self._resolve(key)
        try:
            path.unlink()
        except FileNotFoundError:
            pass  # deleting an already-absent object is not an error

    def object_exists(self, key: str) -> bool:
        return self._resolve(key).exists()

    def object_size(self, key: str) -> int:
        path = self._resolve(key)
        if not path.exists():
            raise ObjectNotFoundError(key)
        return path.stat().st_size

    def _sign(self, key: str, expires_at: int) -> str:
        message = f"{key}:{expires_at}".encode()
        return hmac.new(self.signing_secret.encode("utf-8"), message, hashlib.sha256).hexdigest()

    def generate_presigned_url(self, key: str, expires_in_seconds: int = 3600) -> str:
        expires_at = int(time.time()) + expires_in_seconds
        signature = self._sign(key, expires_at)
        return f"{self.base_url}/{key}?expires={expires_at}&signature={signature}"

    def verify_signed_url(self, key: str, expires_at: int, signature: str) -> bool:
        if int(time.time()) > expires_at:
            return False
        expected = self._sign(key, expires_at)
        return hmac.compare_digest(expected, signature)
