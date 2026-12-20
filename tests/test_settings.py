import json

import pytest

from core import settings


@pytest.fixture
def folder(monkeypatch, tmp_path):
    monkeypatch.setenv("OMNICONVERT_DATA", str(tmp_path / "data"))
    return tmp_path / "data"


def test_defaults_without_a_file(folder):
    assert settings.load() == {"shift_menu": True, "tray_hint_shown": False}
    assert not folder.exists()


def test_saved_value_survives(folder):
    settings.save(shift_menu=False)
    assert settings.load() == {"shift_menu": False, "tray_hint_shown": False}


@pytest.mark.parametrize("text", ["{", "[]", '{"shift_menu": "да"}'])
def test_damaged_file_means_defaults(folder, text):
    folder.mkdir()
    (folder / "settings.json").write_text(text, encoding="utf-8")
    assert settings.load()["shift_menu"] is True


def test_unknown_keys_are_kept_for_a_newer_version(folder):
    folder.mkdir()
    (folder / "settings.json").write_text('{"future": 1}', encoding="utf-8")
    settings.save(shift_menu=False)
    assert json.loads((folder / "settings.json").read_text(encoding="utf-8"))["future"] == 1


def test_background_component_lives_in_the_same_folder(folder):
    from core import background
    assert background.data_dir() == folder / "background"
