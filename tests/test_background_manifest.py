"""Список файлов компонента удаления фона совпадает с тем, на чём проходят тесты."""
import importlib.metadata
import json
import re

import background_manifest
from core import background

MANIFEST = json.loads(background.MANIFEST.read_text(encoding="utf-8"))
WHEELS = {f["name"]: f for f in MANIFEST["files"] if f["kind"] == "wheel"}


def wheel_project(name):
    return re.sub(r"[-_.]+", "-", name.split("-")[0]).lower()


def test_manifest_holds_exactly_the_installed_component_libraries():
    expected = background_manifest.component_dists()
    assert {wheel_project(name): name.split("-")[1] for name in WHEELS} == expected
    assert "rembg" in expected and "onnxruntime" in expected and "scipy" in expected


def test_libraries_of_the_main_program_are_not_downloaded_twice():
    for project in ("numpy", "pillow", "pyside6", "pymupdf", "opencv-python-headless"):
        assert project not in background_manifest.component_dists()


def test_wheels_fit_the_built_program():
    python = "cp%d%d" % importlib.metadata.sys.version_info[:2]
    for name in WHEELS:
        python_tag, abi, platform = name[:-4].split("-")[-3:]
        assert platform in ("any", "win_amd64"), name
        assert abi in ("none", "abi3", python), name


def test_every_file_has_an_https_address_size_and_sha256():
    for f in MANIFEST["files"]:
        assert f["url"].startswith("https://"), f
        assert f["size"] > 0
        assert re.fullmatch(r"[0-9a-f]{64}", f["sha256"])
    models = [f for f in MANIFEST["files"] if f["kind"] == "model"]
    assert [f["name"] for f in models] == ["isnet-general-use.onnx"]


def test_import_names_of_the_component_are_known():
    """По ним сборка исключает библиотеки компонента из основной программы."""
    names = background_manifest.component_modules()
    assert {"rembg", "onnxruntime", "scipy", "skimage", "numba", "llvmlite", "pymatting"} <= names
    assert not {"numpy", "PIL", "cv2"} & names
