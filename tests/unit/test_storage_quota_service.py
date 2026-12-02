from app.services.storage_quota_service import remaining_bytes, usage_percentage, would_exceed_quota


def test_would_exceed_quota_true_when_over():
    assert would_exceed_quota(used_bytes=900, limit_bytes=1000, additional_bytes=200) is True


def test_would_exceed_quota_false_when_exact_fit():
    assert would_exceed_quota(used_bytes=800, limit_bytes=1000, additional_bytes=200) is False


def test_remaining_bytes_never_negative():
    assert remaining_bytes(used_bytes=1200, limit_bytes=1000) == 0
    assert remaining_bytes(used_bytes=300, limit_bytes=1000) == 700


def test_usage_percentage():
    assert usage_percentage(500, 1000) == 50.0
    assert usage_percentage(0, 1000) == 0.0
    assert usage_percentage(100, 0) == 100.0  # degenerate limit treated as full
