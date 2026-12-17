from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QLabel, QPushButton, QVBoxLayout, QWidget

from core import catalog
from ui import styles


class Sidebar(QWidget):
    """Категории файлов из каталога и кнопка меню «Отправить»."""
    category_chosen = Signal(str)

    def __init__(self):
        super().__init__()
        self.setFixedWidth(220)
        self.setStyleSheet(styles.SIDEBAR)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 20, 10, 20)
        logo = QLabel("🔄 OmniConvert")
        logo.setStyleSheet(styles.LOGO)
        layout.addWidget(logo)

        group = QButtonGroup(self)
        self.buttons = {}
        titles = {"all": "📁 Все файлы"} | {key: c.title for key, c in catalog.CATEGORIES.items()}
        for key, title in titles.items():
            button = QPushButton(title)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setCheckable(True)
            button.setStyleSheet(styles.CATEGORY_BUTTON)
            button.clicked.connect(lambda _=False, key=key: self.choose(key))
            group.addButton(button)
            layout.addWidget(button)
            self.buttons[key] = button
        self.buttons["all"].setChecked(True)
        layout.addStretch()

        self.send_to = QPushButton("В меню 'Отправить'")
        self.send_to.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_to.setStyleSheet(styles.SEND_TO_BUTTON)
        layout.addWidget(self.send_to)

    @property
    def current(self):
        return next(key for key, button in self.buttons.items() if button.isChecked())

    def choose(self, key):
        self.buttons[key].setChecked(True)
        self.category_chosen.emit(key)

    def show_categories(self, present):
        """Показывает только категории, файлы которых есть в списке."""
        for key, button in self.buttons.items():
            button.setVisible(key == "all" or key in present)
        if not self.buttons[self.current].isVisible():
            self.buttons["all"].setChecked(True)
