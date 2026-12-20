"""Связь с Проводником Windows."""
import ctypes
import os
import sys
import winreg

from PySide6.QtCore import QFile, QFileInfo

from core import catalog
from core.job import ConversionError, remove

# Только текущий пользователь (HKEY_CURRENT_USER), права администратора не нужны
CLASSES = r"Software\Classes"
# Эти же ключи удаляет деинсталлятор, см. installer/OmniConvert.iss
MENU_KEYS = FILES_KEY, FOLDERS_KEY = r"*\shell\OmniConvert", r"Directory\shell\OmniConvert"
SHCNE_ASSOCCHANGED = 0x08000000


def add_to_send_to():
    """Создаёт ярлык в меню «Отправить» и проверяет его. Возвращает путь к ярлыку."""
    if not getattr(sys, "frozen", False):
        raise ConversionError("Ярлык создаётся только из собранной программы OmniConvert.exe")
    folder = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "SendTo")
    link = os.path.join(folder, "OmniConvert.lnk")
    remove(link)  # старый ярлык может вести в папку, откуда программу уже перенесли
    created = QFile.link(sys.executable, link)
    target = QFileInfo(link).symLinkTarget()
    if not created or not target or os.path.normcase(os.path.abspath(target)) != os.path.normcase(sys.executable):
        raise ConversionError(f"Windows не создала ярлык в папке {folder}")
    return link


# ------------------------------------------------------------ меню Проводника


def add_to_explorer_menu():
    """Пункт «OmniConvert» для папок и файлов тех форматов, которые есть в каталоге."""
    if not getattr(sys, "frozen", False):
        raise ConversionError("Пункт меню создаётся только из собранной программы OmniConvert.exe")
    for (key, name), value in _entries().items():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{CLASSES}\{key}") as handle:
            winreg.SetValueEx(handle, name, 0, winreg.REG_SZ, value)
    _notify_explorer()


def remove_from_explorer_menu():
    for key in MENU_KEYS:
        delete_tree(rf"{CLASSES}\{key}")
    _notify_explorer()


def is_in_explorer_menu():
    return _registered_program() is not None


def refresh_explorer_menu():
    """Исправляет пункт, если программу перенесли или в новой версии прибавились форматы.
    Пункт другой, существующей копии программы не трогает."""
    program = _registered_program()
    if program is None or not getattr(sys, "frozen", False):
        return
    ours = os.path.normcase(program) == os.path.normcase(sys.executable)
    if (ours or not os.path.exists(program)) and any(_read(*place) != value for place, value in _entries().items()):
        add_to_explorer_menu()


def delete_tree(path):
    """Удаляет ключ HKEY_CURRENT_USER со всем содержимым, если он есть."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            children = [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
    except FileNotFoundError:
        return
    for child in children:
        delete_tree(rf"{path}\{child}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def _entries():
    """Всё, что пишется в реестр: {(ключ, имя значения): значение}."""
    entries = {(FILES_KEY, "AppliesTo"): _supported_files()}
    for key in MENU_KEYS:
        entries[key, ""] = "OmniConvert"
        entries[key, "Icon"] = f'"{sys.executable}",0'
        entries[key, "MultiSelectModel"] = "Player"  # обычный пункт пропадает, если выделено больше 15 файлов
        entries[rf"{key}\command", ""] = f'"{sys.executable}" "%1"'
    return entries


def _read(key, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, rf"{CLASSES}\{key}") as handle:
            return winreg.QueryValueEx(handle, name)[0]
    except FileNotFoundError:
        return None


def _registered_program():
    for key in MENU_KEYS:
        command = _read(rf"{key}\command", "")
        if command:
            return command.removesuffix('"%1"').strip().strip('"')
    return None


def _supported_files():
    """Условие Проводника: показывать пункт только у файлов, которые программа умеет открыть."""
    extensions = {ext for op in catalog.OPERATIONS for ext in op.sources} | set(catalog.SYNONYMS)
    return " OR ".join(f'System.FileExtension:="{ext}"' for ext in sorted(extensions))


def _notify_explorer():
    """Иначе Проводник может показывать старое меню до перезапуска."""
    ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, 0, None, None)
