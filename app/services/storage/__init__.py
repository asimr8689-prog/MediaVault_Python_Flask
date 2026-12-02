from app.services.storage.base import ObjectNotFoundError, StorageBackend, StorageError
from app.services.storage.local_storage import LocalStorageBackend


def get_storage_backend(config) -> StorageBackend:
    """Factory selecting the backend named by STORAGE_BACKEND.

    'local' always works (used by tests and sandboxed verification).
    'minio' requires the `minio` package and a reachable endpoint —
    see services/storage/minio_storage.py for why it is unverified
    in this build.
    """
    backend = (config.get("STORAGE_BACKEND") or "local").lower()
    if backend == "local":
        return LocalStorageBackend(
            root_dir=config["LOCAL_STORAGE_ROOT"],
            base_url=config.get("LOCAL_STORAGE_BASE_URL", "http://localhost:5000/files"),
            signing_secret=config["SECRET_KEY"],
        )
    if backend == "minio":
        from app.services.storage.minio_storage import MinIOStorageBackend
        return MinIOStorageBackend(
            endpoint=config["MINIO_ENDPOINT"],
            access_key=config["MINIO_ACCESS_KEY"],
            secret_key=config["MINIO_SECRET_KEY"],
            bucket=config["MINIO_BUCKET"],
            secure=config.get("MINIO_SECURE", True),
        )
    raise ValueError(f"Unknown STORAGE_BACKEND: {backend}")


__all__ = [
    "StorageBackend", "StorageError", "ObjectNotFoundError",
    "LocalStorageBackend", "get_storage_backend",
]
