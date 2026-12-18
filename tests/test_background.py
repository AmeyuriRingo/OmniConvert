"""Удаление фона: отдельно скачиваемый компонент."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

import fake_component

from core import background
from core.job import Cancelled


@pytest.fixture
def files(tmp_path):
    return fake_component.files(tmp_path / "source")


@pytest.fixture
def component(tmp_path, files):
    return background.Component({"files": files}, tmp_path / "data")


def leftovers(component):
    return [p.name for p in component.root.iterdir()] if component.root.exists() else []


def test_size_is_known_before_download(component, files):
    assert component.size == sum(f["size"] for f in files)
    assert not component.is_installed()
    assert background.megabytes(300 * 1024 * 1024) == "300 МБ"


def test_install_unpacks_libraries_and_model(component):
    progress = []
    component.install(progress.append)
    assert component.is_installed()
    assert component.model_path().read_bytes() == b"model" * 1000
    assert progress == sorted(progress) and progress[-1] == 100
    assert leftovers(component) == [component.folder.name]

    component.activate()
    try:
        import fakebg
        assert fakebg.VALUE == 42
    finally:
        sys.path.remove(str(component.lib))
        sys.modules.pop("fakebg", None)


def test_corrupted_download_installs_nothing(tmp_path, files):
    files[1]["sha256"] = "0" * 64
    component = background.Component({"files": files}, tmp_path / "data")
    with pytest.raises(background.DownloadError, match="SHA-256"):
        component.install()
    assert not component.is_installed()
    assert leftovers(component) == []


def test_cancel_leaves_nothing(component):
    calls = []

    def check():
        calls.append(1)
        if len(calls) > 1:
            raise Cancelled

    with pytest.raises(Cancelled):
        component.install(check=check)
    assert not component.is_installed()
    assert leftovers(component) == []


def test_archive_leaving_its_folder_is_refused(tmp_path):
    evil = fake_component.wheel(tmp_path / "evil-1.0-py3-none-any.whl", {"../evil.py": "x = 1\n"})
    component = background.Component({"files": [fake_component.entry(evil, "wheel")]}, tmp_path / "data")
    with pytest.raises(background.DownloadError):
        component.install()
    assert not (tmp_path / "data" / "evil.py").exists()
    assert leftovers(component) == []


def test_new_version_replaces_the_old_one(tmp_path, files, component):
    component.install()
    other = tmp_path / "source" / "model2.onnx"
    other.write_bytes(b"other")
    newer = background.Component({"files": [files[0], fake_component.entry(other, "model")]}, component.root)
    assert not newer.is_installed()
    newer.install()
    assert newer.is_installed() and not component.is_installed()
    assert leftovers(newer) == [newer.folder.name]


def test_manifest_is_read_from_a_file(tmp_path, files):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"files": files}), encoding="utf-8")
    assert background.Component.load(path, tmp_path / "data").size == sum(f["size"] for f in files)


MAIN = Path(__file__).parents[1] / "src" / "main.py"


def install_command(tmp_path, manifest):
    env = dict(__import__("os").environ, OMNICONVERT_DATA=str(tmp_path / "data"),
               OMNICONVERT_BACKGROUND_MANIFEST=str(manifest))
    return subprocess.run([sys.executable, str(MAIN), "--install-background"], env=env,
                          capture_output=True, timeout=120).returncode


def test_component_is_installed_from_the_command_line(tmp_path):
    """Так его ставит проверка сборки, без окна."""
    manifest = fake_component.manifest(tmp_path / "source")
    assert install_command(tmp_path, manifest) == 0
    assert background.Component.load(manifest, tmp_path / "data" / "background").is_installed()


def test_command_line_works_where_windows_is_not_russian(tmp_path):
    """Кодировка cp1252 не знает русских букв: вывод сообщения не должен ронять команду."""
    manifest = fake_component.manifest(tmp_path / "source")
    env = dict(__import__("os").environ, OMNICONVERT_DATA=str(tmp_path / "data"),
               OMNICONVERT_BACKGROUND_MANIFEST=str(manifest), PYTHONIOENCODING="cp1252")
    result = subprocess.run([sys.executable, str(MAIN), "--install-background"], env=env,
                            capture_output=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert "Удаление фона установлено" in result.stdout.decode("utf-8")


def test_command_line_install_fails_on_a_corrupted_file(tmp_path):
    manifest = fake_component.manifest(tmp_path / "source")
    data = json.loads(manifest.read_text(encoding="utf-8"))
    data["files"][0]["sha256"] = "0" * 64
    manifest.write_text(json.dumps(data), encoding="utf-8")
    assert install_command(tmp_path, manifest) == 1
    assert not background.Component.load(manifest, tmp_path / "data" / "background").is_installed()


def test_command_line_never_ends_with_an_unhandled_error(tmp_path):
    """В собранной программе необработанная ошибка открывает окно и ждёт клика: проверка сборки зависла бы."""
    env = dict(__import__("os").environ, OMNICONVERT_DATA=str(tmp_path / "data"),
               OMNICONVERT_BACKGROUND_MANIFEST=str(tmp_path / "missing.json"))
    result = subprocess.run([sys.executable, str(MAIN), "--install-background"], env=env,
                            capture_output=True, timeout=120)
    assert result.returncode == 1
    assert b"Traceback" not in result.stderr


def test_component_is_located_before_its_libraries_are_imported(monkeypatch, tmp_path):
    """В собранной программе rembg виден только после того, как найден компонент."""
    from PIL import Image

    from core import images
    from core.job import ConversionError, Job

    order = []

    class Recorder:
        def find_spec(self, name, path=None, target=None):
            if name == "rembg":
                order.append("import rembg")
            return None

    class Model:
        def path(self):
            order.append("locate")
            raise ConversionError("нет компонента")

    monkeypatch.delitem(sys.modules, "rembg", raising=False)
    monkeypatch.setattr(sys, "meta_path", [Recorder(), *sys.meta_path])
    monkeypatch.setattr(images, "BACKGROUND_MODEL", Model())
    Image.new("RGB", (4, 4)).save(tmp_path / "a.png")
    with pytest.raises(ConversionError):
        images.remove_background(Job(str(tmp_path / "a.png"), "png"))
    assert order == ["locate"]
