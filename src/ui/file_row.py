"""Строка очереди: файл, размер, формат результата и состояние."""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QListView, QSizePolicy, QVBoxLayout, QWidget

from core import catalog
from core.tasks import Status
from ui import styles

STATUS_TEXT = {
    Status.WAITING: ("В очереди", styles.MUTED),
    Status.DONE: ("Успешно", styles.SUCCESS),
    Status.FAILED: ("Ошибка", styles.ERROR),
    Status.CANCELLED: ("Отменено", styles.CANCELLED),
}


class ElidedLabel(QLabel):
    """Длинный текст сокращается многоточием в середине и не расширяет окно."""

    def __init__(self, text=""):
        super().__init__(text)
        self._full_text = text
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

    def sizeHint(self):
        size = QFontMetrics(self.font()).size(Qt.TextFlag.TextSingleLine, "...")
        size.setHeight(super().sizeHint().height())
        return size

    def minimumSizeHint(self):
        return self.sizeHint()

    def setText(self, text):
        self._full_text = text
        self._update_elision()

    def resizeEvent(self, event):
        self._update_elision()
        super().resizeEvent(event)

    def _update_elision(self):
        metrics = QFontMetrics(self.font())
        super().setText(metrics.elidedText(self._full_text, Qt.TextElideMode.ElideMiddle, self.width()))


class FileRow(QWidget):
    def __init__(self, file_path, remove_bg=False, parent=None):
        super().__init__(parent)
        self.file_path = file_path
        self.status = None  # ещё не запускали
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

        name = os.path.basename(file_path)
        self.lbl_name = ElidedLabel(name)
        self.lbl_name.setToolTip(name)
        self.lbl_name.setStyleSheet(styles.ROW_NAME)

        try:
            size = f"{os.path.getsize(file_path) / (1024 * 1024):.1f} MB"
        except OSError:
            size = "Unknown"
        lbl_size = QLabel(size)
        lbl_size.setFixedWidth(80)
        lbl_size.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        lbl_size.setStyleSheet(styles.ROW_SIZE)

        arrow = QLabel("→")
        arrow.setFixedWidth(20)
        arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        arrow.setStyleSheet(styles.ROW_ARROW)

        self.combo_format = QComboBox()
        self.combo_format.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        view = QListView()
        view.setMinimumWidth(100)
        self.combo_format.setView(view)
        self.combo_format.setStyleSheet(styles.ROW_COMBO)
        self.set_formats(remove_bg)

        self.lbl_status = QLabel()
        self.lbl_status.setFixedWidth(130)
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.lbl_error = QLabel()
        self.lbl_error.setWordWrap(True)
        self.lbl_error.setStyleSheet(styles.ROW_ERROR)
        self.lbl_error.hide()

        name_layout = QVBoxLayout()
        name_layout.setSpacing(2)
        name_layout.addWidget(self.lbl_name)
        name_layout.addWidget(self.lbl_error)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(15, 10, 15, 10)
        layout.setSpacing(15)
        layout.addLayout(name_layout, stretch=1)
        layout.addWidget(lbl_size)
        layout.addWidget(arrow)
        layout.addWidget(self.combo_format)
        layout.addWidget(self.lbl_status)
        self.reset()

    @property
    def target(self):
        return self.combo_format.currentText()

    @property
    def is_busy(self):
        return self.status in (Status.WAITING, Status.RUNNING)

    def set_formats(self, remove_bg):
        """Заполняет список форматами из каталога, по возможности сохраняя выбранный."""
        current = self.combo_format.currentText()
        self.combo_format.blockSignals(True)
        self.combo_format.clear()
        for title, group in catalog.target_groups(self.file_path, remove_bg).items():
            if self.combo_format.count():
                self.combo_format.insertSeparator(self.combo_format.count())
            self.combo_format.addItem(f"-- {title} --")
            self.combo_format.model().item(self.combo_format.count() - 1).setEnabled(False)
            self.combo_format.addItems(group)
        available = catalog.targets(self.file_path, remove_bg)
        self.combo_format.setCurrentText(
            current if current in available else catalog.default_target(self.file_path, remove_bg))
        self.combo_format.blockSignals(False)
        if self.combo_format.currentText() != current:
            self.combo_format.currentTextChanged.emit(self.combo_format.currentText())

    def formats(self):
        """Форматы, которые можно выбрать (без заголовков групп)."""
        model = self.combo_format.model()
        return [self.combo_format.itemText(i) for i in range(self.combo_format.count())
                if self.combo_format.itemText(i) and model.item(i).isEnabled()]

    def reset(self):
        self.status = None
        self._show("Готов", styles.MUTED)
        self.set_error("")

    def set_state(self, status, message=""):
        self.status = status
        self._show(*STATUS_TEXT[status])
        self.set_error(message)

    def set_progress(self, percent):
        self.status = Status.RUNNING
        self._show(f"Обработка... {percent}%", styles.ACCENT)

    def set_cancelling(self):
        self._show("Отмена...", styles.CANCELLED)

    def set_error(self, reason):
        """Показывает причину ошибки под именем файла, пустая строка её убирает."""
        self.lbl_error.setText(reason)
        self.lbl_error.setVisible(bool(reason))

    def _show(self, text, color):
        self.lbl_status.setText(text)
        self.lbl_status.setStyleSheet(styles.row_status(color))
        self.combo_format.setEnabled(not self.is_busy)
