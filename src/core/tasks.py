"""Фоновые задачи и их очередь."""
import enum
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, wait

from PySide6.QtCore import QObject, Signal

from core import catalog
from core.job import Cancelled, ConversionError, Job, friendly_error

HEAVY_AT_ONCE = 2


class Status(enum.Enum):
    WAITING = enum.auto()
    RUNNING = enum.auto()
    DONE = enum.auto()
    FAILED = enum.auto()
    CANCELLED = enum.auto()


class Task:
    """Работа и её итог. action получает Job и делает дело, всё остальное происходит здесь."""

    def __init__(self, job, action, heavy=False):
        self.job = job
        self.action = action
        self.heavy = heavy
        self.status = Status.WAITING
        self.message = ""

    @property
    def outputs(self):
        return self.job.outputs

    def cancel(self):
        self.job.cancel()

    def run(self):
        try:
            self.job.check()
            self.status = Status.RUNNING
            self.job.progress(0)
            self.action(self.job)
        except Cancelled:
            self._finish(Status.CANCELLED)
        except Exception as e:
            if self.job.is_cancelled:  # остановленная на полпути работа часто завершается ошибкой
                self._finish(Status.CANCELLED)
                return
            print(f"Error processing {self.job.source}:", file=sys.stderr)
            traceback.print_exc(file=sys.stderr)
            self._finish(Status.FAILED, friendly_error(e))
        else:
            self.status = Status.DONE

    def _finish(self, status, message=""):
        self.job.discard_outputs()
        self.message = message
        self.status = status


class ConvertTask(Task):
    def __init__(self, source, target, output_dir=None, optimize=False, remove_bg=False):
        self.operation = catalog.find(source, target, remove_bg)
        super().__init__(Job(source, target, output_dir, optimize), self._convert,
                         heavy=self.operation is not None and self.operation.heavy)

    def _convert(self, job):
        if not os.path.exists(job.source):
            raise ConversionError("Файл не найден")
        if self.operation is None:
            ext = catalog.extension(job.source) or "без расширения"
            raise ConversionError(f"Конвертация {ext} → {job.target.upper()} не поддерживается")
        self.operation.run(job)


class TaskQueue(QObject):
    """Выполняет задачи в потоках. Тяжёлых одновременно не больше двух, лёгкие их не ждут."""
    progress = Signal(object, int)  # задача, процент
    ended = Signal(object)          # задача; приходит один раз, чем бы она ни закончилась
    _finished_in_thread = Signal(object)

    def __init__(self):
        super().__init__()
        self._heavy = ThreadPoolExecutor(HEAVY_AT_ONCE)
        self._light = ThreadPoolExecutor(os.cpu_count())
        self._futures = {}
        self._finished_in_thread.connect(self._end)

    @property
    def busy(self):
        return bool(self._futures)

    def start(self, task):
        task.job.on_progress = lambda percent: self.progress.emit(task, percent)
        self._futures[task] = (self._heavy if task.heavy else self._light).submit(self._run, task)

    def _run(self, task):
        task.run()
        self._finished_in_thread.emit(task)

    def _end(self, task):
        del self._futures[task]
        self.ended.emit(task)

    def cancel_all(self):
        """Останавливает начатое, ожидающее снимает сразу."""
        for task, future in list(self._futures.items()):
            task.cancel()
            if future.cancel():
                task.run()  # отменённая до начала задача ничего не делает, только меняет статус
                self._end(task)

    def shut_down(self, patience=3):
        """Отменяет всё и ждёт. False: осталась работа, которую нельзя прервать, а ждать её долго.

        Недописанный файл дожидаемся в любом случае: иначе он останется на диске."""
        self.cancel_all()
        deadline = time.monotonic() + patience
        while wait(self._futures.values(), timeout=0.05).not_done:
            if time.monotonic() > deadline and not any(task.job.is_writing for task in self._futures):
                return False
        return True
