"""Внешние программы и модель, которые лежат внутри сборки."""
import os
import sys
from dataclasses import dataclass
from typing import Callable

import imageio_ffmpeg
import pypandoc

from core import background
from core.job import ConversionError


@dataclass(frozen=True)
class Tool:
    name: str
    locate: Callable[[], str]  # путь к программе или исключение, если её нет
    kind: str = "программа"
    hint: str = ""  # как её получить

    @property
    def title(self):
        return f"{self.kind} {self.name}"

    def missing(self):
        """Что сказать, когда её нет."""
        text = f"не найдена {self.title}, без неё этот файл не конвертировать"
        return f"{text}. {self.hint}" if self.hint else text

    def path(self):
        try:
            return self.locate()
        except (OSError, RuntimeError) as e:
            text = self.missing()
            raise ConversionError(text[0].upper() + text[1:]) from e

    def is_available(self):
        try:
            return bool(self.path())
        except ConversionError:
            return False


# Собранной программе модель и библиотеки для неё даёт отдельно скачиваемый компонент
# (core/background.py). Из исходников годится и модель в папке models, её кладёт
# scripts/fetch_model.py, а библиотеки берутся из окружения
MODEL_DIR = None if getattr(sys, "frozen", False) else os.path.join(os.path.dirname(__file__), "..", "..", "models")
MODEL_NAME = "isnet-general-use"
INSTALL_HINT = ("Удаление фона ставится отдельно: кнопка «Скачать удаление фона» в окне программы "
                "или команда OmniConvert.exe --install-background")


def model_path():
    component = background.component()
    if component.is_installed():
        component.activate()
        return str(component.model_path())
    path = MODEL_DIR and os.path.abspath(os.path.join(MODEL_DIR, MODEL_NAME + ".onnx"))
    if not path or not os.path.isfile(path):
        raise OSError("Компонент удаления фона не установлен")
    return path


FFMPEG = Tool("FFmpeg", imageio_ffmpeg.get_ffmpeg_exe)
PANDOC = Tool("Pandoc", pypandoc.get_pandoc_path)
BACKGROUND_MODEL = Tool(MODEL_NAME, model_path, kind="модель удаления фона", hint=INSTALL_HINT)


def warm_up():
    """Первый поиск проверяет программы запуском, и это бывает долго. Следующие мгновенны."""
    for tool in (FFMPEG, PANDOC):
        tool.is_available()
