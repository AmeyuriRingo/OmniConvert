"""Одна работа над файлом: отмена, прогресс, внешние программы и запись результата."""
import itertools
import os
import subprocess
import threading
import time
import uuid
import zipfile
from contextlib import contextmanager

import pymupdf
from PIL import UnidentifiedImageError


class ConversionError(Exception):
    """Ошибка с текстом, который можно показать пользователю."""


class Cancelled(BaseException):
    """Пользователь отменил работу. Не Exception, чтобы библиотеки не приняли отмену за свою ошибку."""


def friendly_error(error):
    if isinstance(error, ConversionError):
        return str(error)
    if isinstance(error, UnidentifiedImageError):
        return "Файл повреждён или это не изображение"
    if isinstance(error, (pymupdf.FileDataError, zipfile.BadZipFile)):
        return "Файл повреждён или его формат не соответствует расширению"
    if isinstance(error, PermissionError):
        return "Нет доступа к файлу или папке. Возможно, файл открыт в другой программе"
    return str(error) or type(error).__name__


class Job:
    def __init__(self, source, target, output_dir=None, optimize=False):
        self.source = source
        self.target = target.lower()
        self.output_dir = output_dir or os.path.dirname(source)
        self.optimize = optimize
        self.outputs = []
        self.percent = 0
        self.on_progress = lambda percent: None
        self._cancelled = threading.Event()
        self._process = None
        self._process_lock = threading.Lock()
        self._temp = None

    @property
    def stem(self):
        return os.path.splitext(os.path.basename(self.source))[0]

    def progress(self, percent):
        self.percent = percent
        self.on_progress(percent)

    # ------------------------------------------------------------ отмена

    def cancel(self):
        """Вызывается из другого потока: завершает внешнюю программу, остальное остановит check()."""
        self._cancelled.set()
        with self._process_lock:
            if self._process:
                self._process.kill()

    @property
    def is_cancelled(self):
        return self._cancelled.is_set()

    def check(self):
        if self.is_cancelled:
            raise Cancelled

    # ------------------------------------------------------------ внешние программы

    @property
    def process_is_running(self):
        return self._process is not None

    @contextmanager
    def process(self, cmd, **options):
        """Запускает программу без окна консоли и дожидается её завершения."""
        with self._process_lock:
            self.check()
            process = subprocess.Popen(cmd, creationflags=subprocess.CREATE_NO_WINDOW, **options)
            self._process = process
        try:
            with process:
                try:
                    yield process
                except BaseException:
                    process.kill()
                    raise
        finally:
            with self._process_lock:
                self._process = None
        self.check()

    # ------------------------------------------------------------ запись результата

    def save(self, suffix, write):
        """Сохраняет результат рядом с исходником или в выбранной папке: имя исходника + suffix."""
        self.save_as(self.stem + suffix, write)

    def save_as(self, stem, write):
        """Пишет во временный файл и даёт ему свободное имя: готовые файлы не перезаписываются,
        недописанные не остаются."""
        self.check()
        self._temp = os.path.join(self.output_dir, f".{uuid.uuid4().hex}.part.{self.target}")
        try:
            write(self._temp)
            self.check()
            self.outputs.append(self._rename_to_free_name(stem))
        finally:
            remove(self._temp)
            self._temp = None

    def _rename_to_free_name(self, stem):
        for number in itertools.count(1):
            name = stem if number == 1 else f"{stem} ({number})"
            path = os.path.join(self.output_dir, f"{name}.{self.target}")
            try:
                os.rename(self._temp, path)  # в Windows не заменяет существующий файл
                return path
            except FileExistsError:
                continue

    @property
    def is_writing(self):
        """На диске лежит недописанный файл, выходить из программы ещё нельзя."""
        temp = self._temp
        return temp is not None and os.path.exists(temp)

    def discard_outputs(self):
        while self.outputs:
            remove(self.outputs.pop())


def remove(path):
    """Удаляет файл, если он есть. Антивирус может держать новый файл открытым доли секунды."""
    for attempt in range(20):
        try:
            os.remove(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)
