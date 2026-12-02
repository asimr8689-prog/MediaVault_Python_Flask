import hashlib
import io

from app.utils.checksums import is_duplicate, sha256_of_bytes, sha256_of_file, sha256_of_stream


def test_sha256_of_bytes_matches_hashlib():
    data = b"hello mediavault"
    assert sha256_of_bytes(data) == hashlib.sha256(data).hexdigest()


def test_sha256_of_stream_matches_bytes_version():
    data = b"x" * (2 * 1024 * 1024 + 7)  # spans multiple chunks
    stream = io.BytesIO(data)
    assert sha256_of_stream(stream, chunk_size=1024) == sha256_of_bytes(data)


def test_sha256_of_stream_restores_position():
    data = b"some file content"
    stream = io.BytesIO(data)
    stream.seek(3)
    sha256_of_stream(stream)
    assert stream.tell() == 3


def test_sha256_of_file(tmp_path):
    path = tmp_path / "sample.bin"
    data = b"\x00\x01\x02" * 10000
    path.write_bytes(data)
    assert sha256_of_file(str(path)) == sha256_of_bytes(data)


def test_is_duplicate_case_insensitive():
    digest = sha256_of_bytes(b"content")
    assert is_duplicate(digest, digest.upper())
    assert not is_duplicate(digest, sha256_of_bytes(b"other content"))
    assert not is_duplicate("", digest)
    assert not is_duplicate(digest, "")
