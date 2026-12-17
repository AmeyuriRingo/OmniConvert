import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QListWidget, QListWidgetItem

from core import catalog
from ui import styles
from ui.file_row import FileRow


class FileList(QListWidget):
    """Очередь файлов. Строку можно найти по пути к файлу."""
    format_changed = Signal(object)  # строка

    def __init__(self):
        super().__init__()
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setStyleSheet(styles.FILE_LIST)
        self._items = {}  # путь -> (элемент списка, строка)

    def rows(self):
        return [self.itemWidget(self.item(i)) for i in range(self.count())]

    def visible_rows(self):
        return [self.itemWidget(self.item(i)) for i in range(self.count()) if not self.item(i).isHidden()]

    def __contains__(self, path):
        return path in self._items

    def add(self, path, remove_bg):
        item = QListWidgetItem(self)
        row = FileRow(path, remove_bg)
        row.combo_format.currentTextChanged.connect(lambda _: self.format_changed.emit(row))
        item.setSizeHint(row.sizeHint())
        self.setItemWidget(item, row)
        self._items[path] = (item, row)
        return row

    def row(self, path):
        return self._items[path][1] if path in self._items else None

    def fit(self, row):
        """Строка стала выше или ниже, например появилась причина ошибки."""
        self._items[row.file_path][0].setSizeHint(row.sizeHint())

    def clear(self):
        super().clear()
        self._items.clear()

    def show_category(self, category):
        for item, row in self._items.values():
            item.setHidden(category != "all" and catalog.category(row.file_path) != category)

    def categories(self):
        return {catalog.category(path) for path in self._items}

    @staticmethod
    def expand_folders(paths):
        """Вместо папки возвращает известные программе файлы из неё и всех вложенных папок."""
        for path in paths:
            if not os.path.isdir(path):
                yield os.path.normpath(path)
                continue
            for folder, _, names in os.walk(path):
                for name in sorted(names):
                    if catalog.category(name):
                        yield os.path.normpath(os.path.join(folder, name))
