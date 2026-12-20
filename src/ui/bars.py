"""Нижняя часть окна: строка итога и панель действий."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QWidget

from ui import styles

EMPTY_TEXT = "Добавьте файлы или медиа для начала."


def button(text, style, width, height):
    result = QPushButton(text)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    result.setStyleSheet(style)
    if width:
        result.setFixedSize(width, height)
    else:
        result.setFixedHeight(height)
    return result


def checkbox(text):
    result = QCheckBox(text)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    result.setStyleSheet(styles.CHECKBOX)
    return result


class StatusBar(QWidget):
    """Итог работы; во время работы кнопка «Отменить», после неё «Открыть папку».
    Меню кнопки «Быстрый вход» наполняет ui/quick_entry.py."""

    def __init__(self):
        super().__init__()
        self.label = QLabel(EMPTY_TEXT)
        self.label.setStyleSheet(styles.STATUS_TEXT)
        self.cancel = button("Отменить", styles.CANCEL_BUTTON, 160, 34)
        self.open_folder = button("📂 Открыть папку", styles.OPEN_FOLDER_BUTTON, 160, 34)
        self.quick = button("⚡ Быстрый вход", styles.CLEAR_BUTTON, 170, 34)
        self.cancel.hide()
        self.open_folder.hide()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label, stretch=1)
        layout.addWidget(self.cancel)
        layout.addWidget(self.open_folder)
        layout.addWidget(self.quick)


class ActionBar(QWidget):
    def __init__(self):
        super().__init__()
        self.output = button("📂 Сохранять рядом с оригиналом", styles.OUTPUT_BUTTON, None, 45)
        self.optimize = checkbox(" Сжать файлы")
        self.remove_bg = checkbox(" Удалить фон")
        # Без компонента удаления фона вместо галочки кнопка, которая его скачивает
        self.get_background = button("📥 Скачать удаление фона", styles.CLEAR_BUTTON, None, 34)
        self.get_background.hide()
        self.zip = checkbox(" В ZIP-архив")
        self.clear = button("Очистить список", styles.CLEAR_BUTTON, 150, 45)
        self.convert = button("Конвертировать", styles.CONVERT_BUTTON, 160, 45)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.output)
        layout.addSpacing(15)
        for option in (self.optimize, self.remove_bg, self.get_background, self.zip):
            layout.addWidget(option)
            layout.addSpacing(10)
        layout.addStretch()
        layout.addWidget(self.clear)
        layout.addSpacing(10)
        layout.addWidget(self.convert)
