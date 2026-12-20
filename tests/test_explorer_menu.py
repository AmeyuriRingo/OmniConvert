"""Пункт «OmniConvert» в меню Проводника: записи реестра только текущего пользователя."""
import sys
import uuid
import winreg

import pytest

from core import catalog, shell
from core.job import ConversionError

FILES = r"*\shell\OmniConvert"
FOLDERS = r"Directory\shell\OmniConvert"


@pytest.fixture
def classes(monkeypatch):
    """Отдельная ветка HKCU вместо Software\\Classes: меню Проводника при тестах не меняется."""
    root = rf"Software\OmniConvert-test-{uuid.uuid4().hex}"
    monkeypatch.setattr(shell, "CLASSES", root)
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, root).Close()
    yield root
    shell.delete_tree(root)


@pytest.fixture
def exe(monkeypatch, tmp_path):
    path = tmp_path / "Новая папка" / "OmniConvert.exe"
    path.parent.mkdir()
    path.write_bytes(b"")
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(path))
    return str(path)


def value(classes, key, name=""):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{classes}\{key}") as handle:
        return winreg.QueryValueEx(handle, name)[0]


def exists(path):
    try:
        winreg.OpenKey(winreg.HKEY_CURRENT_USER, path).Close()
    except FileNotFoundError:
        return False
    return True


@pytest.mark.parametrize("key", [FILES, FOLDERS])
def test_entry_opens_the_program_with_the_selected_item(classes, exe, key):
    shell.add_to_explorer_menu()
    assert value(classes, key) == "OmniConvert"
    assert value(classes, key, "Icon") == f'"{exe}",0'
    assert value(classes, key, "MultiSelectModel") == "Player"  # иначе пункт пропадает после 15 файлов
    assert value(classes, key + r"\command") == f'"{exe}" "%1"'


def test_entry_is_shown_only_for_formats_of_the_catalog(classes, exe):
    shell.add_to_explorer_menu()
    condition = value(classes, FILES, "AppliesTo")
    shown = {part.split('"')[1] for part in condition.split(" OR ")}
    assert shown == {ext for op in catalog.OPERATIONS for ext in op.sources} | set(catalog.SYNONYMS)
    assert '.exe"' not in condition
    with pytest.raises(FileNotFoundError):
        value(classes, FOLDERS, "AppliesTo")


def test_removal_leaves_nothing(classes, exe):
    neighbour = rf"{classes}\*\shell\Other"
    winreg.CreateKey(winreg.HKEY_CURRENT_USER, neighbour).Close()
    assert not shell.is_in_explorer_menu()
    shell.add_to_explorer_menu()
    assert shell.is_in_explorer_menu()
    shell.remove_from_explorer_menu()
    assert not shell.is_in_explorer_menu()
    assert not exists(rf"{classes}\{FILES}") and not exists(rf"{classes}\{FOLDERS}")
    assert exists(neighbour)
    shell.remove_from_explorer_menu()  # повторное выключение не ошибка


def test_entry_needs_the_built_program(classes, monkeypatch):
    monkeypatch.delattr(sys, "frozen", raising=False)
    with pytest.raises(ConversionError, match="OmniConvert.exe"):
        shell.add_to_explorer_menu()
    assert not shell.is_in_explorer_menu()


def test_moved_program_repairs_its_entry(classes, exe, monkeypatch, tmp_path):
    shell.add_to_explorer_menu()
    moved = tmp_path / "OmniConvert.exe"
    (tmp_path / "Новая папка" / "OmniConvert.exe").rename(moved)
    monkeypatch.setattr(sys, "executable", str(moved))
    shell.refresh_explorer_menu()
    assert value(classes, FILES + r"\command") == f'"{moved}" "%1"'


def test_new_version_updates_the_list_of_formats(classes, exe):
    shell.add_to_explorer_menu()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{classes}\{FILES}", access=winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, "AppliesTo", 0, winreg.REG_SZ, "old")
    shell.refresh_explorer_menu()
    assert value(classes, FILES, "AppliesTo") != "old"


def test_refresh_does_not_take_the_entry_from_another_copy(classes, exe, monkeypatch, tmp_path):
    shell.add_to_explorer_menu()
    monkeypatch.setattr(sys, "executable", str(tmp_path / "other.exe"))
    shell.refresh_explorer_menu()
    assert value(classes, FILES + r"\command") == f'"{exe}" "%1"'


def test_refresh_does_not_turn_the_entry_on(classes, exe):
    shell.refresh_explorer_menu()
    assert not shell.is_in_explorer_menu()


def test_uninstaller_removes_every_key_the_program_writes():
    from pathlib import Path

    script = (Path(__file__).parents[1] / "installer" / "OmniConvert.iss").read_text(encoding="utf-8-sig")
    for key in shell.MENU_KEYS:
        line = next(line for line in script.splitlines() if rf'Subkey: "Software\Classes\{key}"' in line)
        assert "Root: HKCU" in line and "uninsdeletekey" in line and "dontcreatekey" in line


def test_refresh_of_a_correct_entry_does_not_disturb_explorer(classes, exe, monkeypatch):
    """Уведомление перерисовывает рабочий стол, при каждом запуске оно не нужно."""
    shell.add_to_explorer_menu()
    monkeypatch.setattr(shell, "_notify_explorer", lambda: pytest.fail("запись не менялась"))
    shell.refresh_explorer_menu()
