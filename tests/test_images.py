import pytest
from PIL import Image


def only(created):
    assert len(created) == 1
    return next(iter(created.values()))


@pytest.mark.parametrize("mode,color", [("RGBA", (255, 0, 0, 0)), ("LA", (0, 0))])
def test_transparent_pixels_become_white_in_jpg(tmp_path, convert, mode, color):
    Image.new(mode, (20, 20), color).save(tmp_path / "a.png")
    ok, message, created = convert(tmp_path / "a.png", "JPG")
    assert ok, message
    assert Image.open(only(created)).convert("RGB").getpixel((10, 10)) == (255, 255, 255)


def test_transparent_palette_becomes_white_in_jpg(tmp_path, convert):
    image = Image.new("P", (20, 20), 0)
    image.putpalette([0, 0, 0, 255, 0, 0])
    image.save(tmp_path / "a.gif", transparency=0)
    ok, message, created = convert(tmp_path / "a.gif", "JPG")
    assert ok, message
    assert Image.open(only(created)).convert("RGB").getpixel((10, 10)) == (255, 255, 255)


def test_print_colors_jpg_converts_to_png(tmp_path, convert):
    Image.new("CMYK", (20, 20), (0, 0, 0, 0)).save(tmp_path / "a.jpg")
    ok, message, _ = convert(tmp_path / "a.jpg", "PNG")
    assert ok, message


def test_phone_photo_keeps_its_rotation(tmp_path, convert):
    exif = Image.Exif()
    exif[0x0112] = 6  # камера была повёрнута на 90 градусов
    Image.new("RGB", (80, 60)).save(tmp_path / "photo.jpg", exif=exif)
    ok, message, created = convert(tmp_path / "photo.jpg", "PNG")
    assert ok, message
    assert Image.open(only(created)).size == (60, 80)


@pytest.mark.parametrize("target", ["GIF", "WEBP"])
def test_animation_keeps_frames_and_speed(tmp_path, convert, target):
    frames = [Image.new("RGB", (40, 40), c) for c in ("red", "green", "blue")]
    frames[0].save(tmp_path / "a.gif", save_all=True, append_images=frames[1:], duration=[100, 200, 300], loop=0)
    ok, message, created = convert(tmp_path / "a.gif", target)
    assert ok, message
    with Image.open(only(created)) as result:
        durations = []
        for index in range(result.n_frames):
            result.seek(index)
            result.load()
            durations.append(result.info["duration"])
    assert durations == [100, 200, 300]


def test_broken_image_has_a_human_explanation(tmp_path, convert):
    (tmp_path / "a.png").write_bytes(b"not an image")
    ok, message, created = convert(tmp_path / "a.png", "JPG")
    assert not ok
    assert "повреждён" in message
    assert created == {}
