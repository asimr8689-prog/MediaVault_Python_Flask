"""Storage backend interface.

The application depends only on this abstract interface, never on a
concrete backend, so MinIO (production) and the local filesystem
(development / sandbox verification) are interchangeable. A backend is
selected once, in app/config.py, from the STORAGE_BACKEND env var.
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class StorageError(Exception):
    pass


class ObjectNotFoundError(StorageError):
    pass


class StorageBackend(ABC):
    @abstractmethod
    def put_object(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> None:
        """Write `data` under `key`, overwriting any existing object."""

    @abstractmethod
    def get_object(self, key: str) -> bytes:
        """Return the full contents of the object at `key`.

        Raises ObjectNotFoundError if it does not exist.
        """

    @abstractmethod
    def delete_object(self, key: str) -> None:
        """Delete the object at `key`. Must not raise if it is already gone
        (cleanup paths call this defensively after a failed upload).
        """

    @abstractmethod
    def object_exists(self, key: str) -> bool:
        ...

    @abstractmethod
    def generate_presigned_url(self, key: str, expires_in_seconds: int = 3600) -> str:
        """Return a time-limited URL suitable for direct client download."""

    @abstractmethod
    def object_size(self, key: str) -> int:
        ...
