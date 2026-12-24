"""Следит за кнопками по таймеру и открывает круговое меню. Решения принимает core/drag.py."""
from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QCursor

from core import drag

INTERVAL = 15
DROP_DELAY = 200  # кнопку отпустили, но сами файлы приходят чуть позже


class DragWatcher(QObject):
    def __init__(self, menu, parent=None):
        super().__init__(parent)
        self.menu = menu
        self.trigger = drag.DragTrigger(drag.cursor_is_over_file_manager)
        self._timer = QTimer(self, interval=INTERVAL, timeout=self.tick)
        self._closing = QTimer(self, singleShot=True, interval=DROP_DELAY, timeout=menu.hide)

    @property
    def is_running(self):
        return self._timer.isActive()

    def start(self):
        self._timer.start()

    def stop(self):
        self._timer.stop()
        self._closing.stop()
        self.menu.hide()

    def tick(self):
        position = QCursor.pos()
        decision = self.trigger.step(drag.read_input((position.x(), position.y())), self.menu.state())
        if decision is drag.OPEN:
            self._closing.stop()
            self.menu.popup(position)
        elif decision is drag.CLOSE and not self._closing.isActive():
            self._closing.start()
