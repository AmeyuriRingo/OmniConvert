"""Каталог операций: единственное место, где описано, что программа умеет."""
import dataclasses
import shutil

import pypandoc
import pytest
from PIL import Image

from core import catalog


@pytest.fixture
def no_pandoc(monkeypatch):
    monkeypatch.setenv("PYPANDOC_PANDOC", "no-such-pandoc.exe")
    pypandoc.clean_pandocpath_cache()
    yield
    pypandoc.clean_pandocpath_cache()


def replace_operation(monkeypatch, run, **changes):
    """Меняет в каталоге одну запись, как это сделал бы разработчик."""
    monkeypatch.setattr(catalog, "OPERATIONS", [
        dataclasses.replace(op, **changes) if op.run is run else op for op in catalog.OPERATIONS])


@pytest.mark.parametrize("synonym,name", [("a.jpeg", "a.jpg"), ("A.TIF", "a.tiff")])
def test_synonyms_behave_like_the_main_extension(synonym, name):
    assert catalog.category(synonym) == catalog.category(name) == "image"
    assert catalog.targets(synonym) == catalog.targets(name)
    assert catalog.default_target(synonym) == catalog.default_target(name)


def test_tif_photo_converts(tmp_path, convert):
    Image.new("RGB", (10, 10)).save(tmp_path / "a.tif")
    ok, message, created = convert(tmp_path / "a.tif", "JPG")
    assert ok, message
    assert list(created) == ["a_converted.jpg"]


def test_new_output_format_needs_one_change(monkeypatch, tmp_path, convert):
    from core.images import convert_image

    old = next(op for op in catalog.OPERATIONS if op.run is convert_image)
    replace_operation(monkeypatch, convert_image, targets=(*old.targets, "TIFF"))
    Image.new("RGB", (10, 10)).save(tmp_path / "a.png")
    assert "TIFF" in catalog.targets("a.png")
    ok, message, created = convert(tmp_path / "a.png", "TIFF")
    assert ok, message
    assert Image.open(created["a_converted.tiff"]).format == "TIFF"


def test_new_input_format_needs_one_change(monkeypatch, sample_dir, tmp_path, convert):
    from core.media import convert_media

    assert catalog.category("a.m4a") is None
    old = next(op for op in catalog.OPERATIONS if op.run is convert_media and op.category == "audio")
    monkeypatch.setattr(catalog, "OPERATIONS", [
        dataclasses.replace(op, sources=op.sources | {".m4a"}) if op is old else op for op in catalog.OPERATIONS])
    shutil.copy(sample_dir / "audio.aac", tmp_path / "a.m4a")
    assert catalog.category("a.m4a") == "audio"
    ok, message, _ = convert(tmp_path / "a.m4a", "MP3")
    assert ok, message


def test_formats_without_their_program_are_not_offered(no_pandoc):
    assert catalog.targets("a.docx") == []
    assert "Pandoc" in catalog.refusal("a.docx")
    assert catalog.targets("a.pdf") == ["DOCX", "PDF"]
    assert catalog.refusal("a.pdf") is None


def test_unknown_extension_is_refused_with_a_reason():
    assert catalog.targets("a.xyz") == []
    assert ".xyz" in catalog.refusal("a.xyz")


def test_background_removal_offers_only_transparent_formats():
    assert catalog.targets("a.jpg", remove_bg=True) == ["PNG", "WEBP", "GIF"]
    assert catalog.default_target("a.jpg", remove_bg=True) == "PNG"
    assert catalog.targets("a.mp4", remove_bg=True) == catalog.targets("a.mp4")


@pytest.mark.parametrize("name,target,expected", [
    ("a.png", "JPG", True), ("a.png", "WEBP", True), ("a.png", "BMP", False), ("a.png", "GIF", False),
    ("a.mp4", "MKV", False), ("a.mp3", "OGG", False), ("a.docx", "MD", False)])
def test_compression_is_known_per_format(name, target, expected):
    assert catalog.can_compress(name, target) is expected


def test_every_declared_compression_makes_files_smaller(tmp_path, convert):
    Image.effect_mandelbrot((300, 300), (-2, -1.5, 1, 1.5), 100).convert("RGB").save(tmp_path / "a.bmp")
    for target in filter(lambda t: catalog.can_compress("a.bmp", t), catalog.targets("a.bmp")):
        sizes = []
        for optimize in (False, True):
            ok, message, created = convert(tmp_path / "a.bmp", target, optimize=optimize)
            assert ok, message
            sizes.append(next(iter(created.values())).stat().st_size)
        assert sizes[1] < sizes[0], target


@pytest.fixture
def no_model(monkeypatch, tmp_path):
    from core import tools

    monkeypatch.setattr(tools, "MODEL_DIR", str(tmp_path / "empty"))


def test_background_is_removed_by_the_bundled_model_without_internet(monkeypatch, tmp_path, convert):
    import pooch
    from PIL import ImageDraw

    def no_download(*args, **kwargs):
        raise AssertionError("модель не должна скачиваться")

    monkeypatch.setattr(pooch, "retrieve", no_download)
    for variable in ("REMBG_HOME", "U2NET_HOME"):  # модели, скачанные раньше, не в счёт
        monkeypatch.setenv(variable, str(tmp_path / "no-cache"))
    image = Image.new("RGB", (320, 320), "white")
    ImageDraw.Draw(image).ellipse((100, 100, 220, 220), fill="red")
    image.save(tmp_path / "ball.jpg")
    ok, message, created = convert(tmp_path / "ball.jpg", "PNG", remove_bg=True)
    assert ok, message
    with Image.open(created["ball_nobg.png"]) as result:
        alpha = result.getchannel("A")
        assert alpha.getpixel((10, 10)) < 10 and alpha.getpixel((160, 160)) > 245


def test_without_the_model_background_removal_is_not_offered(no_model):
    assert not catalog.can_remove_bg("a.png")
    assert catalog.targets("a.png", remove_bg=True) == catalog.targets("a.png")
