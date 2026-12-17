from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout

from ui import styles


class DropZone(QFrame):
    """Поле для перетаскивания файлов; щелчок открывает выбор файлов."""
    dropped = Signal(list)
    clicked = Signal()

    def __init__(self):
        super().__init__()
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(150)
        self.setStyleSheet(styles.DROP_ZONE)
        label = QLabel("Перетащите файлы сюда\nили нажмите для выбора")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        QVBoxLayout(self).addWidget(label)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls():
            self.setStyleSheet(styles.DROP_ZONE_ACTIVE)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self.setStyleSheet(styles.DROP_ZONE)

    def dropEvent(self, event):
        self.setStyleSheet(styles.DROP_ZONE)
        self.dropped.emit([url.toLocalFile() for url in event.mimeData().urls()])

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
