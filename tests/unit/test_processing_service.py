import pytest
from PIL import Image

from app.services.processing_service import (
    THUMBNAIL_SIZES,
    UnsupportedMediaError,
    extract_document_metadata,
    extract_image_metadata,
    generate_all_thumbnails,
    generate_multiple_sizes,
    generate_thumbnail,
    is_processable_image,
)


@pytest.fixture
def sample_image_path(tmp_path):
    path = tmp_path / "sample.jpg"
    img = Image.new("RGB", (1200, 800), color=(120, 160, 200))
    img.save(path, format="JPEG")
    return str(path)


@pytest.fixture
def sample_png_path(tmp_path):
    path = tmp_path / "sample.png"
    img = Image.new("RGBA", (600, 600), color=(10, 20, 30, 255))
    img.save(path, format="PNG")
    return str(path)


def test_is_processable_image():
    assert is_processable_image("jpg")
    assert is_processable_image(".PNG")
    assert not is_processable_image("pdf")
    assert not is_processable_image("docx")


def test_extract_image_metadata_real_file(sample_image_path):
    meta = extract_image_metadata(sample_image_path)
    assert meta.width == 1200
    assert meta.height == 800
    assert meta.format == "JPEG"


def test_extract_image_metadata_invalid_file_raises(tmp_path):
    bogus = tmp_path / "not_an_image.jpg"
    bogus.write_bytes(b"this is not image data")
    with pytest.raises(UnsupportedMediaError):
        extract_image_metadata(str(bogus))


def test_generate_thumbnail_respects_bounding_box(sample_image_path):
    data = generate_thumbnail(sample_image_path, 150)
    import io
    with Image.open(io.BytesIO(data)) as thumb:
        assert max(thumb.size) <= 150
        # Aspect ratio preserved (1200:800 == 3:2)
        assert abs(thumb.width / thumb.height - 1200 / 800) < 0.02


def test_generate_all_thumbnails_produces_every_configured_size(sample_image_path):
    thumbnails = generate_all_thumbnails(sample_image_path)
    assert set(thumbnails.keys()) == {name for name, _ in THUMBNAIL_SIZES}
    for data in thumbnails.values():
        assert len(data) > 0


def test_generate_multiple_sizes_custom(sample_image_path):
    sizes = generate_multiple_sizes(sample_image_path, [64, 256])
    assert set(sizes.keys()) == {64, 256}


def test_png_with_alpha_converts_to_rgb_jpeg(sample_png_path):
    # Would previously fail since JPEG has no alpha channel; verifies the
    # RGBA -> RGB conversion path in generate_thumbnail.
    data = generate_thumbnail(sample_png_path, 100)
    import io
    with Image.open(io.BytesIO(data)) as thumb:
        assert thumb.mode == "RGB"


def test_extract_document_metadata(tmp_path):
    doc = tmp_path / "notes.txt"
    doc.write_text("hello")
    meta = extract_document_metadata(str(doc), "txt")
    assert meta["extension"] == "txt"
    assert meta["size_bytes"] == 5
    assert meta["supports_rich_metadata"] is False
