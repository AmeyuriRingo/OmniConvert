from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPushButton, QWidget

from ui import styles


class FormatBar(QWidget):
    """«Применить ко всем» и склейка PDF."""
    format_chosen = Signal(str)

    def __init__(self):
        super().__init__()
        label = QLabel("Применить ко всем:")
        label.setStyleSheet(styles.FORMAT_LABEL)
        self.combo = QComboBox()
        self.combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.combo.setStyleSheet(styles.FORMAT_COMBO)
        self.combo.activated.connect(lambda index: self.format_chosen.emit(self.combo.itemText(index)))
        self.merge = QPushButton("Склеить в один PDF")
        self.merge.setCursor(Qt.CursorShape.PointingHandCursor)
        self.merge.setStyleSheet(styles.MERGE_BUTTON)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(5, 5, 5, 5)
        layout.addWidget(label)
        layout.addWidget(self.combo)
        layout.addSpacing(15)
        layout.addWidget(self.merge)
        layout.addStretch()

    def set_formats(self, formats):
        self.combo.clear()
        self.combo.addItems(formats)
