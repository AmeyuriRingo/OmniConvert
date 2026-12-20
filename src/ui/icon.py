"""Значок программы для трея и заголовка окна."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF

from ui import styles


def app_icon():
    """Две встречные стрелки на синем квадрате."""
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(styles.ACCENT))
    painter.drawRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
    white = QColor(styles.TEXT)
    for y, tail, head in ((23, 14, 50), (41, 50, 14)):
        back = 12 if head < tail else -12
        painter.setPen(QPen(white, 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(tail, y), QPointF(head + back, y))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(white)
        painter.drawPolygon(QPolygonF([QPointF(head, y), QPointF(head + back, y - 10), QPointF(head + back, y + 10)]))
    painter.end()
    return QIcon(pixmap)
