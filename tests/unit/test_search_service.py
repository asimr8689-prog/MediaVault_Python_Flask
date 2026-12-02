from app.services.search_service import normalize_sort


def test_normalize_sort_defaults():
    assert normalize_sort(None, None) == ("created_at", "desc")


def test_normalize_sort_rejects_unknown_field():
    assert normalize_sort("password_hash", "asc") == ("created_at", "asc")


def test_normalize_sort_accepts_known_field_and_direction():
    assert normalize_sort("filename", "asc") == ("filename", "asc")
    assert normalize_sort("size_bytes", "desc") == ("size_bytes", "desc")


def test_normalize_sort_direction_defaults_to_desc_on_garbage():
    assert normalize_sort("filename", "sideways") == ("filename", "desc")
