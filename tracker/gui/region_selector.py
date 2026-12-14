"""Dimmed, keyboard-friendly Qt overlay for selecting the OCR capture rectangle."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QMouseEvent, QPainter, QPen
from PySide6.QtWidgets import QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from tracker.gui.theme import THEMES


class RegionSelectionOverlay(QDialog):
    """Draw a rectangle over one monitor and confirm it before returning."""

    def __init__(self, parent=None, screen=None, reduce_motion: bool = False, theme_name: str = "dark"):
        super().__init__(parent)
        screen = screen or QGuiApplication.primaryScreen()
        if screen is None:
            raise RuntimeError("Es wurde kein Bildschirm gefunden.")

        self._screen = screen
        self._screen_geometry = screen.geometry()
        self._drag_origin = None
        self._selection = QRect()
        self._reduce_motion = bool(reduce_motion)
        self._theme_name = theme_name if theme_name in THEMES else "dark"
        self._tokens = THEMES[self._theme_name]
        overlay_components = self._tokens["overlay"][5:-1].split(",")
        self._overlay_color = QColor(*(int(component.strip()) for component in overlay_components))
        self._fade_animation: QPropertyAnimation | None = None
        self.selected_region: tuple[int, int, int, int] | None = None
        self.monitor_number = 1
        self._mss_monitor = None

        try:
            import mss

            with mss.mss() as screen_capture:
                monitors = screen_capture.monitors[1:]
            screens = QGuiApplication.screens()
            screen_index = screens.index(screen) if screen in screens else 0
            if not monitors:
                raise RuntimeError("MSS meldet keine verwendbaren Bildschirme.")
            monitor_index = min(screen_index, len(monitors) - 1)
            self.monitor_number = monitor_index + 1
            self._mss_monitor = monitors[monitor_index]
        except Exception as exc:
            raise RuntimeError(f"Bildschirmzuordnung fehlgeschlagen: {exc}") from exc

        self.setWindowTitle("Bildschirmbereich auswählen")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setGeometry(self._screen_geometry)
        self.setMinimumSize(320, 240)

        self._panel = QFrame(self)
        self._panel.setObjectName("selectionPanel")
        self._panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        panel_width = max(280, min(720, self._screen_geometry.width() - 36))
        self._panel.setFixedWidth(panel_width)
        panel_layout = QVBoxLayout(self._panel)
        panel_layout.setContentsMargins(18, 15, 18, 15)
        panel_layout.setSpacing(12)

        header = QHBoxLayout()
        header.setSpacing(14)
        title_block = QVBoxLayout()
        title_block.setSpacing(2)
        self._title = QLabel("Bildschirmbereich wählen")
        self._title.setObjectName("selectionTitle")
        self._title.setStyleSheet("font-size: 15px; font-weight: 900;")
        title_block.addWidget(self._title)
        self._instruction = QLabel("Ziehe einen Rahmen mit der Maus um den Whatnot-Bereich.")
        self._instruction.setWordWrap(True)
        self._instruction.setObjectName("selectionInstruction")
        title_block.addWidget(self._instruction)
        header.addLayout(title_block, 1)

        self._size_label = QLabel("—")
        self._size_label.setObjectName("selectionSize")
        self._size_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._size_label.setMinimumWidth(96)
        header.addWidget(self._size_label, 0, Qt.AlignmentFlag.AlignVCenter)
        panel_layout.addLayout(header)

        footer = QHBoxLayout()
        footer.setSpacing(12)
        hints = QHBoxLayout()
        hints.setSpacing(14)
        hints.addWidget(self._key_hint("Esc", "Abbrechen"))
        hints.addWidget(self._key_hint("Enter", "Bestätigen"))
        footer.addLayout(hints, 1)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._cancel_button = QPushButton("Abbrechen")
        self._cancel_button.setObjectName("selectionCancelButton")
        self._cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self._cancel_button)

        self._confirm_button = QPushButton("Bereich verwenden")
        self._confirm_button.setObjectName("selectionConfirmButton")
        self._confirm_button.setDefault(True)
        self._confirm_button.setEnabled(False)
        self._confirm_button.clicked.connect(self._confirm_selection)
        buttons.addWidget(self._confirm_button)
        footer.addLayout(buttons)
        panel_layout.addLayout(footer)

        self._panel.setStyleSheet(
            f"QFrame#selectionPanel {{ background: {self._tokens['glass']}; "
            f"border: 1px solid {self._tokens['glass_border']}; border-radius: 18px; }}"
            "QLabel { color: #F5F7F9; background: transparent; border: 0; }"
            "QLabel#selectionInstruction { color: #C9D0D8; font-size: 13px; font-weight: 600; }"
            "QLabel#selectionSize { color: #F5F7F9; background: #252C36; "
            f"border: 1px solid {self._tokens['glass_border']}; border-radius: 10px; "
            "padding: 6px 10px; font-size: 14px; font-weight: 900; }"
            "QLabel#keyHint { color: #C9D0D8; font-size: 12px; font-weight: 700; }"
            f"QLabel#keyCap {{ color: #F5F7F9; background: {self._tokens['key_bg']}; "
            f"border: 1px solid {self._tokens['key_border']}; border-bottom-width: 2px; "
            "border-radius: 7px; padding: 2px 7px; font-size: 11px; font-weight: 900; }"
            "QPushButton { min-height: 36px; padding: 0 14px; color: #F5F7F9; "
            "background: #303741; border: 1px solid #414A55; border-radius: 12px; "
            "font-size: 13px; font-weight: 800; }"
            "QPushButton:hover { background: #3A434F; }"
            "QPushButton:pressed { background: #252B34; }"
            "QPushButton:focus { border: 2px solid #F2BF26; }"
            "QPushButton:disabled { background: #252B34; color: #7D8794; border-color: #363E4A; }"
            "QPushButton#selectionConfirmButton { color: #15150F; font-weight: 900; "
            "background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFD34C, stop:1 #F2BF26); "
            "border-color: #F2BF26; }"
            "QPushButton#selectionConfirmButton:hover { background: #FFD34C; }"
            "QPushButton#selectionConfirmButton:disabled { color: #858078; "
            "background: #6A5A2A; border-color: #6A5A2A; }"
        )
        self._panel.adjustSize()
        self._place_panel()
        self._panel.raise_()

    @staticmethod
    def _key_hint(key: str, action: str) -> QWidget:
        widget = QWidget()
        widget.setStyleSheet("background: transparent;")
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        key_label = QLabel(key)
        key_label.setObjectName("keyCap")
        key_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label = QLabel(action)
        label.setObjectName("keyHint")
        layout.addWidget(key_label)
        layout.addWidget(label)
        return widget

    def _place_panel(self) -> None:
        self._panel.adjustSize()
        x = max(12, (self.width() - self._panel.width()) // 2)
        y = max(12, self.height() - self._panel.height() - 20)
        self._panel.move(x, y)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_panel()

    def showEvent(self, event):
        super().showEvent(event)
        self._place_panel()
        self._panel.raise_()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), self._overlay_color)

        if not self._selection.isNull():
            accent = QColor(self._tokens["accent"])
            painter.fillRect(self._selection, QColor(accent.red(), accent.green(), accent.blue(), 35))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(accent, 2))
            painter.drawRoundedRect(self._selection.adjusted(1, 1, -1, -1), 8, 8)

            handle_size = 10
            handles = (
                self._selection.topLeft(),
                self._selection.topRight(),
                self._selection.bottomLeft(),
                self._selection.bottomRight(),
            )
            painter.setPen(QPen(QColor(self._tokens["accent"]), 2))
            painter.setBrush(QColor(245, 247, 249))
            for point in handles:
                painter.drawRoundedRect(
                    QRect(point.x() - handle_size // 2, point.y() - handle_size // 2, handle_size, handle_size),
                    2,
                    2,
                )

            tag_text = f"{self._selection.width()} × {self._selection.height()} px"
            metrics = painter.fontMetrics()
            tag_width = metrics.horizontalAdvance(tag_text) + 18
            tag_rect = QRect(
                self._selection.left(),
                max(10, self._selection.top() - 31),
                tag_width,
                24,
            )
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(242, 191, 38, 245))
            painter.drawRoundedRect(tag_rect, 8, 8)
            painter.setPen(QColor(21, 21, 15))
            painter.drawText(tag_rect, Qt.AlignmentFlag.AlignCenter, tag_text)

        painter.end()

    def _refresh_selection_info(self) -> None:
        if self._selection.isNull():
            self._size_label.setText("—")
            return
        self._size_label.setText(
            f"{self._selection.width()} × {self._selection.height()} px"
        )

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.position().toPoint()
            self._selection = QRect(self._drag_origin, self._drag_origin)
            self._confirm_button.setEnabled(False)
            self._instruction.setText("Ziehe weiter und lasse die Maustaste am Ziel los.")
            self._refresh_selection_info()
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent):
        if self._drag_origin is not None:
            current = event.position().toPoint()
            self._selection = QRect(self._drag_origin, current).normalized()
            self._refresh_selection_info()
            self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton and self._drag_origin is not None:
            current = event.position().toPoint()
            self._selection = QRect(self._drag_origin, current).normalized()
            self._drag_origin = None
            self._refresh_selection_info()
            if self._selection.width() < 40 or self._selection.height() < 40:
                self._selection = QRect()
                self._size_label.setText("—")
                self._instruction.setText("Der Bereich ist zu klein. Bitte größer ziehen.")
                self._confirm_button.setEnabled(False)
            else:
                self._instruction.setText("Bereich markiert. Enter bestätigt die Auswahl.")
                self._confirm_button.setEnabled(True)
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _confirm_selection(self) -> None:
        if self._selection.isNull() or self._mss_monitor is None:
            return

        geometry = self._screen_geometry
        monitor = self._mss_monitor
        scale_x = monitor["width"] / max(1, geometry.width())
        scale_y = monitor["height"] / max(1, geometry.height())

        x = monitor["left"] + round(self._selection.left() * scale_x)
        y = monitor["top"] + round(self._selection.top() * scale_y)
        width = max(1, round(self._selection.width() * scale_x))
        height = max(1, round(self._selection.height() * scale_y))
        self.selected_region = (x, y, width, height)
        self.accept()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if self._confirm_button.isEnabled():
                self._confirm_selection()
                return
        super().keyPressEvent(event)


def select_region(
    parent=None,
    screen=None,
    reduce_motion: bool = False,
    theme_name: str = "dark",
) -> tuple[tuple[int, int, int, int], int] | None:
    """Return a confirmed physical-pixel rectangle and MSS monitor index.

    ``theme_name`` controls the dimming token; the floating instruction panel
    remains dark for legibility in both app themes.
    """
    dialog = RegionSelectionOverlay(
        parent=parent, screen=screen, reduce_motion=reduce_motion, theme_name=theme_name
    )
    dialog.showFullScreen()
    if not reduce_motion:
        dialog.setWindowOpacity(0.0)
        animation = QPropertyAnimation(dialog, b"windowOpacity", dialog)
        animation.setDuration(160)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        dialog._fade_animation = animation
        animation.start()
    if dialog.exec() == QDialog.DialogCode.Accepted and dialog.selected_region:
        return dialog.selected_region, dialog.monitor_number
    return None
