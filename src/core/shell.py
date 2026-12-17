"""Связь с Проводником Windows."""
import os
import sys

from PySide6.QtCore import QFile, QFileInfo

from core.job import ConversionError, remove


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
