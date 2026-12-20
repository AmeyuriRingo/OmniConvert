"""Круговое меню под курсором во время перетаскивания файлов.

Устройство меню (сектор кольца, приём файлов без кражи фокуса, отложенный запуск после drop)
взято из DragShift (dragshift/radial.py), Copyright (c) 2026 DragShift contributors, лицензия
MIT, текст в THIRD-PARTY-NOTICES.md. Пункты и геометрия в core/wheel.py.
"""
import math

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from core import wheel
from core.drag import Menu
from ui import styles

SIZE = 400
GAP = 3.2  # промежуток между секторами в градусах


def ring_sector(center, start, span):
    """Сектор кольца; углы как в Qt: 0 справа, против часовой стрелки."""
    def square(radius):
        return QRectF(center.x() - radius, center.y() - radius, 2 * radius, 2 * radius)

    path = QPainterPath()
    path.arcMoveTo(square(wheel.R_OUT), start)
    path.arcTo(square(wheel.R_OUT), start, span)
    path.arcTo(square(wheel.R_IN), start + span, -span)
    path.closeSubpath()
    return path


class WheelMenu(QWidget):
    """Открывается невидимым и появляется, только когда система подтвердит, что над ним файлы.
    Поэтому выделение рамкой или перенос окна с зажатым Shift ничего не показывают."""
    chosen = Signal(object, list)  # wheel.Choice, пути

    def __init__(self, remove_bg=lambda: False):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAcceptDrops(True)
        self.resize(SIZE, SIZE)
        self._remove_bg = remove_bg
        self._clear()

    def _clear(self):
        self.has_files = False
        self.paths = []
        self.choices = []
        self.caption = ""
        self.hovered = None

    def popup(self, position):
        self._clear()
        screen = (QGuiApplication.screenAt(position) or QGuiApplication.primaryScreen()).geometry()
        corner = position - QPoint(SIZE // 2, SIZE // 2)
        corner.setX(max(screen.left(), min(corner.x(), screen.right() + 1 - SIZE)))
        corner.setY(max(screen.top(), min(corner.y(), screen.bottom() + 1 - SIZE)))
        self.move(corner)
        self.show()
        self.raise_()

    def state(self):
        """Для DragTrigger: None, если меню закрыто."""
        if not self.isVisible():
            return None
        center = self.geometry().center()
        return Menu((center.x(), center.y()), self.has_files)

    # ------------------------------------------------------------ перетаскивание

    def dragEnterEvent(self, event):
        paths = [url.toLocalFile() for url in event.mimeData().urls() if url.isLocalFile()]
        if not paths:
            event.ignore()
            return
        if paths != self.paths:
            self.paths = paths
            self.choices = wheel.choices(paths, self._remove_bg())
            self.caption = wheel.describe(paths)
        self.has_files = True
        self._accept(event)
        self.update()

    def dragMoveEvent(self, event):
        self._hover(self._sector_at(event.position()))
        self._accept(event)

    def dragLeaveEvent(self, event):
        self._hover(None)

    def dropEvent(self, event):
        number = self._sector_at(event.position())
        self.hide()
        if number is None:
            event.ignore()
            return
        self._accept(event)
        choice, paths = self.choices[number], list(self.paths)
        # Проводник ждёт, пока мы вернёмся отсюда, поэтому сама работа начнётся чуть позже
        QTimer.singleShot(0, lambda: self.chosen.emit(choice, paths))

    @staticmethod
    def _accept(event):
        # С зажатым Shift Проводник предлагает «переместить» и после этого удалил бы исходный файл
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()

    def _sector_at(self, position):
        return wheel.sector(position.x() - SIZE / 2, position.y() - SIZE / 2, len(self.choices))

    def _hover(self, number):
        if number != self.hovered:
            self.hovered = number
            self.update()

    # ------------------------------------------------------------ рисование

    def sector_center(self, number):
        angle = math.radians(number * 360 / len(self.choices))
        radius = (wheel.R_IN + wheel.R_OUT) / 2
        return QPointF(SIZE / 2 + radius * math.sin(angle), SIZE / 2 - radius * math.cos(angle))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(SIZE / 2, SIZE / 2)
        # Совсем прозрачное место пропускает мышь насквозь, и о файлах мы бы не узнали
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 1))
        painter.drawEllipse(center, wheel.R_REACH, wheel.R_REACH)
        if not self.has_files:
            return
        count = len(self.choices)
        for number, choice in enumerate(self.choices):
            hovered = number == self.hovered
            painter.setPen(QPen(QColor(styles.WHEEL_BORDER), 1))
            painter.setBrush(QColor(styles.ACCENT if hovered else styles.WHEEL))
            if count == 1:
                ring = QPainterPath()
                ring.addEllipse(center, wheel.R_OUT, wheel.R_OUT)
                ring.addEllipse(center, wheel.R_IN, wheel.R_IN)
                painter.drawPath(ring)
            else:
                span = 360 / count
                painter.drawPath(ring_sector(center, 90 - (number + 0.5) * span + GAP / 2, span - GAP))
            self._text(painter, self.sector_center(number), choice.label, 14 if choice.target else 11, 92)
        painter.setPen(QPen(QColor(styles.WHEEL_BORDER), 1))
        painter.setBrush(QColor(styles.WHEEL))
        hub = wheel.R_HUB if self.choices else wheel.R_HUB + 30
        painter.drawEllipse(center, hub, hub)
        self._text(painter, center, self.caption, 13 if len(self.caption) < 10 else 11, 2 * hub - 8)

    @staticmethod
    def _text(painter, center, text, size, width):
        font = QFont("Segoe UI")
        font.setPixelSize(size)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(styles.TEXT))
        painter.drawText(QRectF(center.x() - width / 2, center.y() - 24, width, 48),
                         Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, text)
