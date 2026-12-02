
import jwt
import pytest

from app.utils.security import (
    decode_token,
    hash_api_key,
    hash_password,
    issue_access_token,
    issue_refresh_token,
    verify_password,
)

SECRET = "unit-test-secret"


def test_hash_password_and_verify_roundtrip():
    hashed = hash_password("Password123")
    assert hashed != "Password123"
    assert verify_password("Password123", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_verify_password_handles_empty_hash():
    assert verify_password("anything", "") is False
    assert verify_password("anything", None) is False


def test_hash_api_key_is_deterministic_and_sha256_length():
    key = "mvk_abcdef123456"
    h1 = hash_api_key(key)
    h2 = hash_api_key(key)
    assert h1 == h2
    assert len(h1) == 64  # hex sha256


def test_issue_and_decode_access_token():
    token = issue_access_token(SECRET, "user-1", "org-1", "editor")
    payload = decode_token(SECRET, token)
    assert payload["sub"] == "user-1"
    assert payload["org"] == "org-1"
    assert payload["role"] == "editor"
    assert payload["type"] == "access"


def test_issue_refresh_token_has_no_role_claim():
    token = issue_refresh_token(SECRET, "user-1")
    payload = decode_token(SECRET, token)
    assert payload["type"] == "refresh"
    assert "role" not in payload


def test_decode_token_wrong_secret_raises():
    token = issue_access_token(SECRET, "user-1", "org-1", "viewer")
    with pytest.raises(jwt.InvalidSignatureError):
        decode_token("a-different-secret", token)


def test_decode_expired_token_raises():
    token = issue_access_token(SECRET, "user-1", "org-1", "viewer", ttl_minutes=-1)
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_token(SECRET, token)
