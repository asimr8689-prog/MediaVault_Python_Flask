from datetime import UTC, datetime, timedelta

from app.utils.tokens import (
    compute_expiry,
    generate_api_key,
    generate_share_token,
    generate_storage_key,
    is_expired,
)


def test_generate_share_token_length_and_uniqueness():
    tokens = {generate_share_token() for _ in range(100)}
    assert len(tokens) == 100  # extremely unlikely to collide
    assert all(len(t) == 32 for t in tokens)


def test_generate_api_key_prefix():
    key = generate_api_key()
    assert key.startswith("mvk_")
    assert len(key) > 20


def test_generate_storage_key_namespacing():
    key = generate_storage_key("org-123", "asset-456", "jpg")
    assert key == "orgs/org-123/assets/asset-456.jpg"


def test_compute_expiry_none_means_never():
    assert compute_expiry(None) is None


def test_compute_expiry_in_future():
    expiry = compute_expiry(2)
    assert expiry > datetime.now(UTC)
    assert expiry < datetime.now(UTC) + timedelta(hours=3)


def test_is_expired_none_never_expires():
    assert is_expired(None) is False


def test_is_expired_past_and_future():
    past = datetime.now(UTC) - timedelta(hours=1)
    future = datetime.now(UTC) + timedelta(hours=1)
    assert is_expired(past) is True
    assert is_expired(future) is False


def test_is_expired_handles_naive_datetime():
    naive_past = datetime.utcnow() - timedelta(hours=1)
    assert is_expired(naive_past) is True
