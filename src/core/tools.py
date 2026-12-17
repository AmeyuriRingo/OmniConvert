"""Внешние программы и модель, которые лежат внутри сборки."""
import os
import sys
from dataclasses import dataclass
from typing import Callable

import imageio_ffmpeg
import pypandoc

from core.job import ConversionError


@dataclass(frozen=True)
class Tool:
    name: str
    locate: Callable[[], str]  # путь к программе или исключение, если её нет
    kind: str = "программа"

    @property
    def title(self):
        return f"{self.kind} {self.name}"

    def path(self):
        try:
            return self.locate()
        except (OSError, RuntimeError) as e:
            raise ConversionError(f"Не найдена {self.title}, без неё этот файл не конвертировать") from e

    def is_available(self):
        try:
            return bool(self.path())
        except ConversionError:
            return False


# Модель кладёт в папку models скрипт scripts/fetch_model.py, в сборке она в _internal/models
MODEL_DIR = os.path.join(getattr(sys, "_MEIPASS", os.path.join(os.path.dirname(__file__), "..", "..")), "models")
MODEL_NAME = "isnet-general-use"


def model_path():
    path = os.path.abspath(os.path.join(MODEL_DIR, MODEL_NAME + ".onnx"))
    if not os.path.isfile(path):
        raise OSError(f"Нет файла {path}")
    return path


FFMPEG = Tool("FFmpeg", imageio_ffmpeg.get_ffmpeg_exe)
PANDOC = Tool("Pandoc", pypandoc.get_pandoc_path)
BACKGROUND_MODEL = Tool(MODEL_NAME, model_path, kind="модель удаления фона")


def warm_up():
    """Первый поиск проверяет программы запуском, и это бывает долго. Следующие мгновенны."""
    for tool in (FFMPEG, PANDOC):
        tool.is_available()
