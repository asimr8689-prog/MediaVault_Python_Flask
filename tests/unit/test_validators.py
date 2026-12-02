import pytest

from app.utils.validators import (
    MAX_FILE_SIZE_BYTES,
    ValidationError,
    assert_no_path_traversal,
    clamp_pagination,
    get_extension,
    is_allowed_extension,
    is_allowed_mime_type,
    is_valid_email,
    is_valid_password,
    is_valid_slug,
    sanitize_filename,
    validate_file_size,
    validate_upload,
)


def test_get_extension_basic():
    assert get_extension("photo.JPG") == "jpg"
    assert get_extension("archive.tar.gz") == "gz"
    assert get_extension("noextension") == ""
    assert get_extension("") == ""


def test_is_allowed_extension():
    assert is_allowed_extension("report.pdf")
    assert is_allowed_extension("image.PNG")
    assert not is_allowed_extension("virus.exe")
    assert not is_allowed_extension("script.sh")


def test_is_allowed_mime_type():
    assert is_allowed_mime_type("image/png")
    assert not is_allowed_mime_type("application/x-msdownload")


def test_validate_file_size_rejects_empty_and_oversized():
    with pytest.raises(ValidationError):
        validate_file_size(0)
    with pytest.raises(ValidationError):
        validate_file_size(-5)
    with pytest.raises(ValidationError):
        validate_file_size(MAX_FILE_SIZE_BYTES + 1)
    validate_file_size(1024)  # should not raise


def test_validate_upload_rejects_bad_extension():
    with pytest.raises(ValidationError, match="extension"):
        validate_upload("malware.exe", "application/octet-stream", 1000)


def test_validate_upload_rejects_bad_mime():
    with pytest.raises(ValidationError, match="MIME"):
        validate_upload("photo.jpg", "application/x-msdownload", 1000)


def test_validate_upload_accepts_good_file():
    validate_upload("photo.jpg", "image/jpeg", 1000)  # should not raise


@pytest.mark.parametrize("raw,expected", [
    ("../../etc/passwd", "passwd"),
    ("..\\windows\\system32\\evil.exe", "evil.exe"),
    ("normal-file_123.PNG", "normal-file_123.PNG"),
    ("", "unnamed"),
    ("...", "unnamed"),
    (".hidden", "hidden"),
])
def test_sanitize_filename(raw, expected):
    assert sanitize_filename(raw) == expected


def test_assert_no_path_traversal_blocks_dotdot():
    with pytest.raises(ValidationError):
        assert_no_path_traversal("..")
    with pytest.raises(ValidationError):
        assert_no_path_traversal("/etc/passwd")
    assert_no_path_traversal("some-folder")  # should not raise


@pytest.mark.parametrize("email,expected", [
    ("user@example.com", True),
    ("bad-email", False),
    ("a@b.co", True),
    ("", False),
])
def test_is_valid_email(email, expected):
    assert is_valid_email(email) is expected


@pytest.mark.parametrize("password,expected", [
    ("Password123", True),
    ("short1", False),
    ("nodigitshere", False),
    ("12345678", False),
])
def test_is_valid_password(password, expected):
    assert is_valid_password(password) is expected


@pytest.mark.parametrize("slug,expected", [
    ("acme-media", True),
    ("Acme_Media", False),
    ("-leading-hyphen", False),
    ("double--hyphen", False),
])
def test_is_valid_slug(slug, expected):
    assert is_valid_slug(slug) is expected


def test_clamp_pagination_defaults_and_bounds():
    assert clamp_pagination(None, None) == (1, 20)
    assert clamp_pagination(0, 0) == (1, 1)
    assert clamp_pagination(-5, 99999) == (1, 100)
    assert clamp_pagination("3", "40") == (3, 40)
    assert clamp_pagination("not-a-number", "also-bad") == (1, 20)
