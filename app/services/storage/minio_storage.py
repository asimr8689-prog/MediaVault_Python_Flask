"""MinIO (S3-compatible) storage backend — production implementation.

NOTE ON VERIFICATION: this backend requires the `minio` package and a
reachable MinIO/S3 endpoint. Neither was available in the sandbox this
project was built in (no network access to install `minio`, no MinIO
server running), so this file has never been imported or executed.
It is written to the same `StorageBackend` interface as
`local_storage.py`, which *is* exercised by the test suite, so the
contract it must satisfy is fully pinned down even though this
specific implementation is unverified. See PROJECT_REPORT.md.
"""
from __future__ import annotations

from datetime import timedelta

from app.services.storage.base import ObjectNotFoundError, StorageBackend, StorageError

try:
    from minio import Minio
    from minio.error import S3Error
except ImportError:  # pragma: no cover - expected in this build environment
    Minio = None
    S3Error = Exception


class MinIOStorageBackend(StorageBackend):
    def __init__(self, endpoint: str, access_key: str, secret_key: str,
                 bucket: str, secure: bool = True):
        if Minio is None:
            raise RuntimeError(
                "The 'minio' package is not installed. Install it to use "
                "MinIOStorageBackend; LocalStorageBackend is available as a "
                "drop-in replacement for development/testing."
            )
        self.bucket = bucket
        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)
        if not self.client.bucket_exists(bucket):
            self.client.make_bucket(bucket)

    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        import io
        try:
            self.client.put_object(
                self.bucket, key, io.BytesIO(data), length=len(data), content_type=content_type,
            )
        except S3Error as exc:
            raise StorageError(str(exc)) from exc

    def get_object(self, key: str) -> bytes:
        try:
            response = self.client.get_object(self.bucket, key)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()
        except S3Error as exc:
            if getattr(exc, "code", "") == "NoSuchKey":
                raise ObjectNotFoundError(key) from exc
            raise StorageError(str(exc)) from exc

    def delete_object(self, key: str) -> None:
        try:
            self.client.remove_object(self.bucket, key)
        except S3Error as exc:
            raise StorageError(str(exc)) from exc

    def object_exists(self, key: str) -> bool:
        try:
            self.client.stat_object(self.bucket, key)
            return True
        except S3Error:
            return False

    def object_size(self, key: str) -> int:
        try:
            stat = self.client.stat_object(self.bucket, key)
            return stat.size
        except S3Error as exc:
            raise ObjectNotFoundError(key) from exc

    def generate_presigned_url(self, key: str, expires_in_seconds: int = 3600) -> str:
        return self.client.presigned_get_object(
            self.bucket, key, expires=timedelta(seconds=expires_in_seconds)
        )
