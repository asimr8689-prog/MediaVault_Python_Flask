"""Checksum / fingerprint helpers used for duplicate-upload detection.

Pure stdlib (hashlib) so these can be exercised in isolation, without a
database or storage backend, both in unit tests and inside background
processing jobs.
"""
from __future__ import annotations

import hashlib
from typing import BinaryIO

DEFAULT_CHUNK_SIZE = 1024 * 1024  # 1 MB


def sha256_of_stream(stream: BinaryIO, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    """Compute a SHA-256 hex digest from a file-like object.

    Reads in chunks so large files never need to be loaded into memory
    at once. Restores the stream position after reading, so a caller
    that still needs to save the file afterward is not affected.
    """
    position = stream.tell() if stream.seekable() else None
    digest = hashlib.sha256()
    for chunk in iter(lambda: stream.read(chunk_size), b""):
        digest.update(chunk)
    if position is not None:
        stream.seek(position)
    return digest.hexdigest()


def sha256_of_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_of_file(path: str, chunk_size: int = DEFAULT_CHUNK_SIZE) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def is_duplicate(checksum_a: str, checksum_b: str) -> bool:
    """Constant-shape comparison; both are already hex digests, not secrets,
    so a plain comparison is fine, but normalizing case avoids false negatives.
    """
    if not checksum_a or not checksum_b:
        return False
    return checksum_a.lower() == checksum_b.lower()
