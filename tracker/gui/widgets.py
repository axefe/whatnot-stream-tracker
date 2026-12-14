"""Small painted controls and vector icons used by the v3 desktop UI.

The app avoids an SVG plugin dependency: all decorative symbols are drawn with
Qt's painter API and remain crisp at the sizes used by the interface.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QColor,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)
from PySide6.QtWidgets import QCheckBox


def icon_pixmap(name: str, color: str, size: int = 24) -> QPixmap:
    """Return a transparent, high-DPI vector-style icon pixmap."""
    physical = max(24, int(size * 2))
    pixmap = QPixmap(physical, physical)
    pixmap.setDevicePixelRatio(2.0)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / 24.0, size / 24.0)
    color_value = QColor(color)
    pen = QPen(color_value)
    pen.setWidthF(2.0)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)

    if name in {"target", "record"}:
        painter.drawEllipse(QRectF(4, 4, 16, 16))
        painter.setBrush(color_value)
        painter.drawEllipse(QRectF(9, 9, 6, 6))
    elif name == "monitor":
        painter.drawRoundedRect(QRectF(3, 4, 18, 13), 2.5, 2.5)
        painter.drawLine(QPointF(9, 21), QPointF(15, 21))
        painter.drawLine(QPointF(12, 17), QPointF(12, 21))
    elif name == "sliders":
        painter.drawLine(QPointF(4, 7), QPointF(20, 7))
        painter.drawLine(QPointF(4, 17), QPointF(20, 17))
        painter.setBrush(QColor(color_value))
        painter.drawEllipse(QRectF(12.5, 4.5, 5, 5))
        painter.drawEllipse(QRectF(6.5, 14.5, 5, 5))
    elif name == "sun":
        painter.drawEllipse(QRectF(8, 8, 8, 8))
        for start, end in (
            ((12, 2), (12, 5)), ((12, 19), (12, 22)),
            ((2, 12), (5, 12)), ((19, 12), (22, 12)),
            ((4.9, 4.9), (7, 7)), ((17, 17), (19.1, 19.1)),
            ((4.9, 19.1), (7, 17)), ((17, 7), (19.1, 4.9)),
        ):
            painter.drawLine(QPointF(*start), QPointF(*end))
    elif name == "moon":
        path = QPainterPath()
        path.moveTo(19.5, 14.0)
        path.cubicTo(17.0, 17.4, 12.0, 18.1, 8.7, 15.1)
        path.cubicTo(5.1, 11.9, 5.2, 6.4, 8.9, 3.3)
        path.cubicTo(4.2, 4.0, 2.2, 9.6, 4.0, 14.0)
        path.cubicTo(6.1, 19.1, 12.1, 21.3, 17.0, 19.0)
        path.cubicTo(18.5, 18.3, 19.3, 16.4, 19.5, 14.0)
        painter.drawPath(path)
    elif name == "play":
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color_value)
        painter.drawPolygon(QPolygonF([QPointF(8, 5), QPointF(19, 12), QPointF(8, 19)]))
    elif name == "pause":
        painter.drawLine(QPointF(9, 5), QPointF(9, 19))
        painter.drawLine(QPointF(15, 5), QPointF(15, 19))
    elif name == "stop":
        painter.setBrush(color_value)
        painter.drawRoundedRect(QRectF(6, 6, 12, 12), 2, 2)
    elif name == "select":
        for x, y, sx, sy in (
            (3, 8, 1, -1), (3, 3, 1, 1),
            (21, 8, -1, -1), (21, 3, -1, 1),
            (3, 16, 1, 1), (3, 21, 1, -1),
            (21, 16, -1, 1), (21, 21, -1, -1),
        ):
            painter.drawLine(QPointF(x, y), QPointF(x + 4 * sx, y))
            painter.drawLine(QPointF(x, y), QPointF(x, y + 4 * sy))
    elif name == "folder":
        path = QPainterPath()
        path.moveTo(3, 7)
        path.quadTo(3, 5, 5, 5)
        path.lineTo(9, 5)
        path.lineTo(11, 7)
        path.lineTo(19, 7)
        path.quadTo(21, 7, 21, 9)
        path.lineTo(21, 17)
        path.quadTo(21, 19, 19, 19)
        path.lineTo(5, 19)
        path.quadTo(3, 19, 3, 17)
        path.closeSubpath()
        painter.drawPath(path)
    elif name == "refresh":
        painter.drawArc(QRectF(4, 4, 16, 16), 40 * 16, 285 * 16)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color_value)
        painter.drawPolygon(QPolygonF([QPointF(18.5, 3.5), QPointF(21, 9), QPointF(15, 8)]))
        painter.drawPolygon(QPolygonF([QPointF(5.5, 20.5), QPointF(3, 15), QPointF(9, 16)]))
    elif name == "capture":
        painter.drawRoundedRect(QRectF(3, 5, 18, 14), 3, 3)
        painter.drawEllipse(QRectF(8, 8, 8, 8))
    elif name == "file":
        painter.drawRoundedRect(QRectF(5, 3, 14, 18), 2, 2)
        painter.drawLine(QPointF(8, 9), QPointF(16, 9))
        painter.drawLine(QPointF(8, 13), QPointF(16, 13))
        painter.drawLine(QPointF(8, 17), QPointF(14, 17))
    else:
        painter.drawEllipse(QRectF(7, 7, 10, 10))

    painter.end()
    return pixmap


def icon(name: str, color: str, size: int = 24) -> QIcon:
    return QIcon(icon_pixmap(name, color, size))


def brand_mark_pixmap(accent: str, accent_highlight: str, ink: str, size: int = 44) -> QPixmap:
    """Draw the concept's rounded gold record mark without an external logo."""
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2.0)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.scale(size / 44.0, size / 44.0)
    gradient = QLinearGradient(4, 2, 38, 42)
    gradient.setColorAt(0.0, QColor(accent_highlight))
    gradient.setColorAt(1.0, QColor(accent))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(gradient)
    painter.drawRoundedRect(QRectF(1, 1, 42, 42), 14, 14)
    painter.setPen(QPen(QColor(0, 0, 0, 34), 1.0))
    painter.drawLine(QPointF(12, 40), QPointF(32, 40))
    painter.setPen(QPen(QColor(ink), 2.2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawEllipse(QRectF(11, 11, 22, 22))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(ink))
    painter.drawEllipse(QRectF(18.5, 18.5, 7, 7))
    painter.end()
    return pixmap


class MotionSwitch(QCheckBox):
    """Accessible checkbox with a compact switch-style painted indicator."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setText("")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("Bewegung reduzieren")
        self.setAccessibleDescription("Schaltet alle Seiten- und Navigationsübergänge ab.")
        self._surface = QColor("#1c2129")
        self._border = QColor("#363e4a")
        self._knob = QColor("#a7b0ba")
        self._accent = QColor("#f2bf26")
        self._focus = QColor("#f2bf26")
        self.toggled.connect(lambda _checked: self.update())

    def set_colors(self, surface: str, border: str, knob: str, accent: str, focus: str) -> None:
        self._surface = QColor(surface)
        self._border = QColor(border)
        self._knob = QColor(knob)
        self._accent = QColor(accent)
        self._focus = QColor(focus)
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(52, 32)

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        track = QRectF(2, 4, 48, 24)
        active = self.isChecked()
        bg = self._accent if active else self._surface
        border = self._accent if active else self._border
        knob = self._surface if active else self._knob
        if not self.isEnabled():
            bg = self._border
            border = self._border
            knob = self._surface
        painter.setPen(QPen(border, 1.2))
        painter.setBrush(bg)
        painter.drawRoundedRect(track, 12, 12)
        knob_x = 27 if active else 5
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(knob)
        painter.drawEllipse(QRectF(knob_x, 7, 18, 18))
        if self.hasFocus():
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(self._focus, 1.5))
            painter.drawRoundedRect(QRectF(0.8, 2.8, 50.4, 26.4), 13, 13)
        painter.end()
