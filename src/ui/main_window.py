import os
import subprocess
from contextlib import contextmanager

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QMainWindow, QMessageBox, QVBoxLayout, QWidget

from core import background, catalog, shell
from core.archive import make_zip
from core.documents import merge_pdfs
from core.images import COMPRESSION
from core.job import Job, friendly_error
from core.tasks import ConvertTask, Status, Task, TaskQueue
from ui import styles
from ui.bars import EMPTY_TEXT, ActionBar, StatusBar
from ui.drop_zone import DropZone
from ui.file_list import FileList
from ui.format_bar import FormatBar
from ui.sidebar import Sidebar


class MainWindow(QMainWindow):
    finished = Signal(str)  # итог конвертации
    hidden = Signal()       # окно закрыли, программа осталась в трее
    closed = Signal()       # окно закрыли насовсем

    def __init__(self):
        super().__init__()
        self.keep_running = lambda: False  # уходить ли в трей при закрытии, решает ui/quick_entry.py
        self.setWindowTitle("OmniConvert")
        self.resize(1000, 650)
        self.setStyleSheet(styles.WINDOW)

        self.queue = TaskQueue()
        self.queue.progress.connect(self._on_progress)
        self.queue.ended.connect(self._on_ended)
        self.output_dir = None
        self._handlers = {}       # задача -> что сделать, когда она закончится
        self._rows_by_task = {}
        self._totals = {}
        self._converted = {}      # строка -> созданные файлы
        self._postponed = False   # кнопки обновятся один раз в конце массового изменения
        self._download = None     # скачивание компонента удаления фона

        self.sidebar = Sidebar()
        self.sidebar.hide()
        self.drop_zone = DropZone()
        self.formats = FormatBar()
        self.formats.hide()
        self.files = FileList()
        self.status = StatusBar()
        self.actions = ActionBar()

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 30, 30, 30)
        content_layout.setSpacing(15)
        for widget in (self.drop_zone, self.formats, self.files, self.status, self.actions):
            content_layout.addWidget(widget)
        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.sidebar)
        layout.addWidget(content)
        self.setCentralWidget(central)

        self.drop_zone.dropped.connect(self.add_files)
        self.drop_zone.clicked.connect(self.browse_files)
        self.sidebar.category_chosen.connect(self._show_category)
        self.sidebar.send_to.clicked.connect(self.add_to_send_to)
        self.formats.format_chosen.connect(self.apply_format_to_all)
        self.formats.merge.clicked.connect(self.merge_pdfs)
        self.files.format_changed.connect(self._on_format_changed)
        self.status.cancel.clicked.connect(self.cancel)
        self.status.open_folder.clicked.connect(self.open_output_folder)
        self.actions.output.clicked.connect(self.select_output_folder)
        self.actions.remove_bg.toggled.connect(self._on_remove_bg_changed)
        self.actions.get_background.clicked.connect(self.download_background)
        self.actions.clear.clicked.connect(self.clear_list)
        self.actions.convert.clicked.connect(self.start_conversion)
        self._update()

    # ------------------------------------------------------------ список файлов

    def browse_files(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Выберите файлы для конвертации")
        if files:
            self.add_files(files)

    def add_files(self, paths):
        refused = []
        for path in FileList.expand_folders(paths):
            if path in self.files:
                continue
            reason = catalog.refusal(path)
            if reason:
                refused.append(f"{os.path.basename(path)} ({reason})")
            else:
                self.files.add(path, self.actions.remove_bg.isChecked())
        text = f"Файлов в очереди: {self.files.count()}" if self.files.count() else EMPTY_TEXT
        if refused:
            more = f" и ещё {len(refused) - 1}" if len(refused) > 1 else ""
            text += f". Не добавлено: {refused[0]}{more}"
        self.status.label.setText(text)
        self._update_categories()
        self._update()

    def clear_list(self):
        self.files.clear()
        self.status.label.setText(EMPTY_TEXT)
        self._totals = {}
        self._update_categories()
        self._update()

    def _update_categories(self):
        present = self.files.categories()
        self.sidebar.setVisible(bool(present))
        self.sidebar.show_categories(present)
        self._show_category(self.sidebar.current)

    def _show_category(self, category):
        self.files.show_category(category)
        self._update_format_bar()

    def _update_format_bar(self):
        """«Применить ко всем» видно, когда в списке файлы одной категории."""
        rows = self.files.visible_rows()
        if len({catalog.category(row.file_path) for row in rows}) != 1:
            self.formats.hide()
            return
        self.formats.set_formats(list(dict.fromkeys(target for row in rows for target in row.formats())))
        self.formats.merge.setVisible(catalog.can_merge([row.file_path for row in rows
                                                         if catalog.extension(row.file_path) == ".pdf"]))
        self.formats.show()

    @contextmanager
    def _many_changes(self):
        self._postponed = True
        try:
            yield
        finally:
            self._postponed = False
            self._update()

    def apply_format_to_all(self, target):
        with self._many_changes():
            for row in self.files.visible_rows():
                if not row.is_busy and target in row.formats():
                    row.combo_format.setCurrentText(target)

    def _on_format_changed(self, row):
        if not row.is_busy:
            row.reset()
            self.files.fit(row)
        self._update()

    def _on_remove_bg_changed(self, checked):
        with self._many_changes():
            for row in self.files.rows():
                if catalog.can_remove_bg(row.file_path) and not row.is_busy:
                    row.set_formats(checked)
                    row.reset()  # тот же формат, но теперь с удалением фона: файл надо сделать заново
                    self.files.fit(row)
            self._update_format_bar()

    # ------------------------------------------------------------ кнопки

    def _update(self):
        if self._postponed:
            return
        busy = self.queue.busy
        rows = self.files.rows()
        finished = bool(rows) and all(row.status is Status.DONE for row in rows)
        self.actions.convert.setVisible(not finished)
        self.actions.convert.setEnabled(not busy)
        self.actions.convert.setText("В процессе..." if busy else "Конвертировать")
        # Настройки читаются при запуске: менять их во время работы бессмысленно
        for control in (self.actions.clear, self.actions.output, self.actions.optimize, self.actions.remove_bg,
                        self.actions.zip):
            control.setEnabled(not busy)
        self.formats.merge.setEnabled(not busy)
        self.status.cancel.setVisible(busy)
        self.status.open_folder.setVisible(not busy and (finished or self._totals.get(Status.DONE, 0) > 0))

        remove_bg = self.actions.remove_bg.isChecked()
        can_remove_bg = any(catalog.can_remove_bg(row.file_path) for row in rows)
        self.actions.remove_bg.setVisible(can_remove_bg)
        self.actions.get_background.setVisible(
            not can_remove_bg and any(catalog.offers_remove_bg(row.file_path) for row in rows))
        self.actions.get_background.setEnabled(not busy)
        compressible = [row.target for row in rows if catalog.can_compress(row.file_path, row.target, remove_bg)]
        self.actions.optimize.setVisible(bool(compressible))
        self.actions.optimize.setToolTip("Действует на " + ", ".join(COMPRESSION))

    # ------------------------------------------------------------ задачи

    def _run(self, task, on_end):
        self._handlers[task] = on_end
        self.queue.start(task)
        self._update()

    def _on_progress(self, task, percent):
        if task is self._download:
            self.status.label.setText(f"Скачивание удаления фона: {percent}%")
            return
        row = self._rows_by_task.get(task)
        if row and not task.job.is_cancelled:
            row.set_progress(percent)

    def _on_ended(self, task):
        self._handlers.pop(task)(task)
        self._update()

    def cancel(self):
        for task, row in self._rows_by_task.items():
            if row.status is Status.RUNNING:
                row.set_cancelling()
        self.queue.cancel_all()
        self._update()

    def bring_forward(self):
        self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        if self.keep_running():
            event.ignore()
            self.hide()
            self.hidden.emit()
            return
        self.queue.cancel_all()  # дождётся их main(), окно закрывается сразу
        super().closeEvent(event)
        self.closed.emit()

    # ------------------------------------------------------------ удаление фона

    def download_background(self):
        component = background.component()
        size = background.megabytes(component.size)
        answer = QMessageBox.question(
            self, "Удаление фона",
            f"Удаление фона ставится отдельно: нейросеть IS-Net и библиотеки для неё, {size}.\n\n"
            "Файлы скачиваются с PyPI и GitHub, каждый проверяется по SHA-256. Скачать?")
        if answer != QMessageBox.StandardButton.Yes or self.queue.busy:
            return
        self.status.label.setText(f"Скачивание удаления фона ({size})...")
        self._download = Task(Job("background", "background"),
                              lambda job: component.install(job.progress, job.check))
        self._run(self._download, self._on_background_downloaded)

    def _on_background_downloaded(self, task):
        self._download = None
        if task.status is Status.DONE:
            self.status.label.setText("Удаление фона установлено")
        elif task.status is Status.CANCELLED:
            self.status.label.setText("Скачивание удаления фона отменено")
        else:
            self.status.label.setText(f"Не удалось скачать удаление фона: {task.message}")

    # ------------------------------------------------------------ конвертация

    def start_conversion(self):
        rows = [row for row in self.files.rows() if row.status is not Status.DONE]
        if self.queue.busy or not rows:
            return
        self._convert(rows)

    def convert_files(self, paths, target):
        """Сразу конвертирует файлы, даже если уже идёт другая работа. Остальной список не трогает."""
        self.add_files(paths)
        rows = [row for row in map(self.files.row, dict.fromkeys(FileList.expand_folders(paths)))
                if row and not row.is_busy and target in row.formats()]
        with self._many_changes():
            for row in rows:
                row.combo_format.setCurrentText(target)
        if rows:
            self._convert(rows)

    def _convert(self, rows):
        if not self._rows_by_task:  # иначе итог будет общий с тем, что уже идёт
            self._totals = {}
            self._converted = {}
        self.status.label.setText("Конвертация начата. Пожалуйста, подождите...")
        optimize, remove_bg = self.actions.optimize.isChecked(), self.actions.remove_bg.isChecked()
        for row in rows:
            row.set_state(Status.WAITING)
            self.files.fit(row)
            task = ConvertTask(row.file_path, row.target, self.output_dir, optimize, remove_bg)
            self._rows_by_task[task] = row
            self._run(task, self._on_converted)

    def _on_converted(self, task):
        row = self._rows_by_task.pop(task)
        row.set_state(task.status, task.message)
        self.files.fit(row)
        self._totals[task.status] = self._totals.get(task.status, 0) + 1
        self._converted[row] = task.outputs
        if self._rows_by_task:
            return
        summary = self._summary()
        # В порядке списка, а не окончания: архив ляжет рядом с первым файлом
        files = [path for row in self.files.rows() for path in self._converted.get(row, [])]
        if self.actions.zip.isChecked() and files and not self._totals.get(Status.CANCELLED):
            self.status.label.setText("Архивация в ZIP...")
            job = Job(files[0], "zip", self.output_dir)
            self._run(Task(job, lambda job: make_zip(job, files)),
                      lambda task: self._finish(f"{summary}. {self._zip_result(task)}"))
        else:
            self._finish(summary)

    def _finish(self, summary):
        self.status.label.setText(summary)
        self.finished.emit(summary)

    def _summary(self):
        parts = [f"Готово: {self._totals.get(Status.DONE, 0)}"]
        for status, word in ((Status.FAILED, "ошибок"), (Status.CANCELLED, "отменено")):
            if self._totals.get(status):
                parts.append(f"{word}: {self._totals[status]}")
        return ", ".join(parts)

    @staticmethod
    def _zip_result(task):
        if task.status is Status.DONE:
            return f"Архив создан: {os.path.basename(task.outputs[0])}"
        if task.status is Status.CANCELLED:
            return "Архив не создан: отменено"
        return f"Ошибка архивации: {task.message}"

    # ------------------------------------------------------------ склейка PDF

    def merge_pdfs(self):
        paths = [row.file_path for row in self.files.visible_rows() if catalog.extension(row.file_path) == ".pdf"]
        if self.queue.busy or not catalog.can_merge(paths):
            return
        self.status.label.setText("Склеиваем PDF...")
        job = Job(paths[0], "pdf", self.output_dir)
        self._run(Task(job, lambda job: merge_pdfs(job, paths)), self._on_merged)

    def _on_merged(self, task):
        if task.status is Status.DONE:
            self.status.label.setText(f"Успешно склеено в: {os.path.basename(task.outputs[0])}")
        elif task.status is Status.CANCELLED:
            self.status.label.setText("Склейка отменена")
        else:
            self.status.label.setText(f"Ошибка при склейке: {task.message}")

    # ------------------------------------------------------------ прочее

    def select_output_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Выберите папку для сохранения")
        if folder:
            self.output_dir = folder
            self.actions.output.setText(f"📂 Сохранять в: {os.path.basename(folder) or folder}")

    def open_output_folder(self):
        rows = self.files.rows()
        if rows:
            subprocess.Popen(["explorer", self.output_dir or os.path.dirname(rows[0].file_path)])

    def add_to_send_to(self):
        try:
            shell.add_to_send_to()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось добавить в меню 'Отправить':\n{friendly_error(e)}")
        else:
            QMessageBox.information(self, "Успех", "OmniConvert добавлен в меню Windows!\nТеперь можно выделить "
                                    "файлы, нажать правую кнопку мыши -> Отправить -> OmniConvert.")
