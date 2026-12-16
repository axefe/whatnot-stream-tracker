"""Desktop window for the Whatnot Stream Tracker (UI/UX-Konzept v3, Release v1.4.4)."""
from __future__ import annotations

import copy
import sys
import tempfile
import time
import uuid
from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRect, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QFont, QFontDatabase, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from tracker.app_paths import (
    bundled_ocr_paths,
    initialize_user_config,
    persist_config,
    resource_path,
)
from tracker.gui.region_selector import select_region
from tracker.gui.formatting import format_duration, format_price
from tracker.gui.theme import THEMES, build_stylesheet
from tracker.gui.update_dialog import UpdateDialog
from tracker.gui.widgets import MotionSwitch, icon, icon_pixmap
from tracker.gui.update_launcher import start_update_helper
from tracker.gui.update_workers import UpdateCheckThread, UpdateDownloadThread
from tracker.gui.worker import TrackerWorker, pil_to_qimage
from tracker.update_config import AUTO_CHECK_DELAY_MS, UPDATE_CHANNEL, UPDATE_MANIFEST_URL
from tracker.update_service import ReleaseInfo

APP_VERSION = "1.4.4"

ANNOUNCE_MS = 4000  # footer message stays visible this long
NAV_SLIDE_MS = 180  # navigation pill slides to the active tab
NAV_BUTTON_MIN_WIDTH = 128  # keeps short tabs balanced with the long German label
NAV_BUTTON_SIZE_GUTTER = 8  # checked font weight and platform style safety room
PAGE_FADE_MS = 160  # page content fades in after a tab change
SALE_FLASH_MS = 700  # "last sale" card highlights after a saved sale


class PreviewLabel(QLabel):
    """Aspect-fit screen preview with a deliberate placeholder state."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._source_pixmap: QPixmap | None = None
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWordWrap(True)
        self.setMinimumHeight(260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setObjectName("previewImage")
        self.setProperty("empty", "true")
        self.show_hint("Noch kein Bild verfügbar.")

    def show_hint(self, text: str) -> None:
        self._source_pixmap = None
        self.setPixmap(QPixmap())
        self.setText(text)
        self._set_empty(True)

    def _set_empty(self, empty: bool) -> None:
        self.setProperty("empty", "true" if empty else "false")
        style = self.style()
        style.unpolish(self)
        style.polish(self)
        self.update()

    def set_image(self, image) -> None:
        pixmap = QPixmap.fromImage(image)
        if pixmap.isNull():
            self.show_hint("Die Bildschirmvorschau konnte nicht geladen werden.")
            return
        self._source_pixmap = pixmap
        self.setText("")
        self._set_empty(False)
        self._render_image()

    def _render_image(self) -> None:
        if self._source_pixmap is None:
            return
        fitted = self._source_pixmap.scaled(
            self.contentsRect().size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.setPixmap(fitted)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._render_image()


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Whatnot Stream Tracker")

        self.config_path, self.config = initialize_user_config()
        self.config.setdefault("ui", {})
        self.config["ui"].setdefault("theme", "dark")
        self.config["ui"].setdefault("reduce_motion", False)
        self.config.setdefault("updates", {})
        self.theme_name = self.config["ui"].get("theme", "dark")
        if self.theme_name not in THEMES:
            self.theme_name = "dark"

        # A bundled Tesseract is preferred; otherwise a user-specified or system
        # installation remains usable for development and manual installs.
        bundled_tesseract, bundled_tessdata = bundled_ocr_paths()
        if bundled_tesseract:
            self.config.setdefault("ocr", {})["tesseract_cmd"] = bundled_tesseract
        if bundled_tessdata:
            self.config.setdefault("ocr", {})["tessdata_dir"] = bundled_tessdata

        self._worker: TrackerWorker | None = None
        self._tracking_state = "ready"
        self._last_worker_error: str | None = None
        self._last_preview_at = 0.0
        self._last_preview = None
        self._active_page = 0
        self._nav_animation: QPropertyAnimation | None = None
        self._page_animation: QPropertyAnimation | None = None
        self._theme_animation: QPropertyAnimation | None = None
        self._footer_animation: QPropertyAnimation | None = None
        self._faded_page: QWidget | None = None
        self._update_check_thread: UpdateCheckThread | None = None
        self._update_download_thread: UpdateDownloadThread | None = None
        self._update_dialog: UpdateDialog | None = None
        self._update_release: ReleaseInfo | None = None
        self._update_installing = False

        # Session figures are measured by the GUI only; worker, writer and
        # output files are not touched by these counters.
        self._sale_count = 0
        self._session_elapsed = 0.0
        self._segment_started: float | None = None
        self._session_timer = QTimer(self)
        self._session_timer.setInterval(1000)
        self._session_timer.timeout.connect(self._refresh_session_clock)
        self._flash_timer = QTimer(self)
        self._flash_timer.setSingleShot(True)
        self._flash_timer.timeout.connect(lambda: self._set_sale_flash(False))

        self._load_font()
        icon_path = resource_path("assets/app.ico")
        if not icon_path.is_file():
            icon_path = resource_path("assets/app-icon.png")
        if icon_path.is_file():
            self.setWindowIcon(QIcon(str(icon_path)))

        self._build_ui()
        self._fit_initial_window_geometry()
        self._preview_timer = QTimer(self)
        self._preview_timer.setInterval(1400)
        self._preview_timer.timeout.connect(self._capture_idle_preview)
        self._apply_theme()
        self._fit_navigation_tabs()
        self._refresh_region_labels()
        self._refresh_controls()
        self._update_output_label()
        QTimer.singleShot(0, self._position_nav_indicator)
        QTimer.singleShot(0, self._position_theme_indicator)
        if UPDATE_MANIFEST_URL.strip():
            self.update_status_label.setText("Updatesuche beim Programmstart aktiviert.")
            QTimer.singleShot(AUTO_CHECK_DELAY_MS, self._check_updates_automatically)
        else:
            self.update_status_label.setText("Update-Quelle nicht konfiguriert; automatische Suche deaktiviert.")

    def _fit_initial_window_geometry(self) -> None:
        """Keep the initial window inside the usable screen area.

        The previous fixed 1060 px default was wider than some Windows
        desktops at scaled resolutions, leaving the theme switch off-screen
        and making the centered navigation look offset in screenshots.
        """
        screen = QApplication.primaryScreen()
        if screen is None:
            self.setMinimumSize(QSize(900, 680))
            self.resize(1060, 760)
            return

        available = screen.availableGeometry()
        if available.width() <= 0 or available.height() <= 0:
            self.setMinimumSize(QSize(900, 680))
            self.resize(1060, 760)
            return

        edge_margin = 24
        usable_width = max(1, available.width() - edge_margin * 2)
        usable_height = max(1, available.height() - edge_margin * 2)
        minimum_width = min(900, usable_width)
        minimum_height = min(680, usable_height)
        width = max(minimum_width, min(1060, usable_width))
        height = max(minimum_height, min(760, usable_height))

        self.setMinimumSize(QSize(minimum_width, minimum_height))
        self.resize(width, height)
        frame = self.frameGeometry()
        self.move(
            available.x() + max(0, (available.width() - frame.width()) // 2),
            available.y() + max(0, (available.height() - frame.height()) // 2),
        )

    def _load_font(self) -> None:
        font_path = resource_path("assets/fonts/Nunito-Variable.ttf")
        families = []
        if font_path.is_file():
            font_id = QFontDatabase.addApplicationFont(str(font_path))
            if font_id >= 0:
                families = QFontDatabase.applicationFontFamilies(font_id)
        self._font_family = families[0] if families else "Segoe UI"
        app = QApplication.instance()
        if app is not None:
            app.setFont(QFont(self._font_family, 10))

    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("appCentral")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("topBar")
        header.setFixedHeight(84)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(22, 8, 22, 8)
        header_layout.setSpacing(0)

        # Keep the left side deliberately empty. Matching fixed side anchors and
        # equal stretches keep navigation centered independently of the controls.
        self.header_left_balance = QWidget()
        self.header_left_balance.setObjectName("headerLeftBalance")
        self.header_left_balance.setFixedWidth(104)
        header_layout.addWidget(self.header_left_balance)

        self.nav_bar = QFrame()
        self.nav_bar.setObjectName("navBar")
        self.nav_bar.setFixedHeight(50)
        self.nav_bar.setFixedWidth(360)
        nav_layout = QHBoxLayout(self.nav_bar)
        nav_layout.setContentsMargins(4, 4, 4, 4)
        nav_layout.setSpacing(2)
        self.nav_indicator = QFrame(self.nav_bar)
        self.nav_indicator.setObjectName("navIndicator")
        self.nav_indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.nav_indicator.lower()
        self.nav_buttons = []
        nav_icons = ("target", "monitor", "sliders")
        for index, (title, icon_name) in enumerate(zip(("Tracken", "Bildschirm", "Einstellungen"), nav_icons)):
            button = QPushButton(title)
            button.setObjectName("navButton")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setMinimumWidth(108)
            # Keep the focus outline inside the 50 px navigation pill.
            button.setFixedHeight(38)
            button.setIconSize(QSize(18, 18))
            button.setProperty("iconName", icon_name)
            button.clicked.connect(lambda _checked=False, page=index: self._show_page(page))
            nav_layout.addWidget(button, 1)
            self.nav_buttons.append(button)
        self.nav_buttons[0].setChecked(True)
        header_layout.addStretch(1)
        header_layout.addWidget(self.nav_bar, 0, Qt.AlignmentFlag.AlignCenter)
        header_layout.addStretch(1)

        # Icon-only, mutually exclusive theme choices: the sun is light mode,
        # the moon is dark mode. Tooltips and accessible names keep the control
        # understandable without adding visible labels to the header.
        self.header_theme_control = QFrame()
        self.header_theme_control.setObjectName("headerThemeControl")
        self.header_theme_control.setFixedSize(104, 48)
        theme_button_layout = QHBoxLayout(self.header_theme_control)
        theme_button_layout.setContentsMargins(4, 4, 4, 4)
        theme_button_layout.setSpacing(4)
        self.header_theme_group = QButtonGroup(self)
        self.header_theme_group.setExclusive(True)
        self.theme_light_header_button = QPushButton()
        self.theme_dark_header_button = QPushButton()
        for button, name, label in (
            (self.theme_light_header_button, "light", "Hellmodus"),
            (self.theme_dark_header_button, "dark", "Dunkelmodus"),
        ):
            button.setObjectName("headerThemeButton")
            button.setCheckable(True)
            button.setFixedSize(36, 36)
            button.setIconSize(QSize(20, 20))
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setAccessibleName(label)
            button.setToolTip(label)
            self.header_theme_group.addButton(button)
            button.clicked.connect(lambda _checked=False, value=name: self._set_theme(value))
            theme_button_layout.addWidget(button)
        theme_button_layout.insertStretch(0, 1)
        theme_button_layout.addStretch(1)
        self.theme_light_header_button.setChecked(self.theme_name == "light")
        self.theme_dark_header_button.setChecked(self.theme_name == "dark")
        header_layout.addWidget(
            self.header_theme_control,
            0,
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
        )
        root.addWidget(header)

        self.stack = QStackedWidget()
        self.stack.setObjectName("mainStack")
        self.track_page = self._build_track_page()
        self.screen_page = self._build_screen_page()
        self.settings_page = self._build_settings_page()
        self.stack.addWidget(self.track_page)
        self.stack.addWidget(self.screen_page)
        self.stack.addWidget(self.settings_page)
        root.addWidget(self.stack, 1)

        footer = QFrame()
        footer.setObjectName("bottomBar")
        footer.setFixedHeight(58)
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(22, 6, 22, 6)
        footer_layout.setSpacing(14)
        self.version_label = QLabel(f"Whatnot Stream Tracker  ·  v{APP_VERSION}")
        self.version_label.setObjectName("versionLabel")
        footer_layout.addWidget(self.version_label)
        self.footer_status = QWidget()
        self.footer_status.setObjectName("footerStatus")
        self.footer_status.setAccessibleName("Statusmeldung")
        footer_status_layout = QHBoxLayout(self.footer_status)
        footer_status_layout.setContentsMargins(0, 0, 0, 0)
        footer_status_layout.setSpacing(8)
        self.footer_dot = QLabel("●")
        self.footer_dot.setObjectName("footerDot")
        self.footer_dot.setProperty("state", "info")
        self.footer_dot.setFixedSize(10, 10)
        self.footer_dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer_status_layout.addWidget(self.footer_dot, 0, Qt.AlignmentFlag.AlignVCenter)
        self.footer_message = QLabel("")
        self.footer_message.setObjectName("footerMessage")
        self.footer_message.setMinimumHeight(24)
        self.footer_message.setWordWrap(True)
        self.footer_message.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        footer_status_layout.addWidget(self.footer_message, 1)
        self._footer_opacity_effect = QGraphicsOpacityEffect(self.footer_status)
        self._footer_opacity_effect.setOpacity(0.0)
        self.footer_status.setGraphicsEffect(self._footer_opacity_effect)
        footer_layout.addWidget(self.footer_status, 1)
        self.open_folder_button = QPushButton("Excel- und CSV-Ordner öffnen")
        self.open_folder_button.setObjectName("secondaryButton")
        self.open_folder_button.setMinimumWidth(208)
        self.open_folder_button.clicked.connect(self._open_output_folder)
        footer_layout.addWidget(self.open_folder_button)
        root.addWidget(footer)

        self._announcement_timer = QTimer(self)
        self._announcement_timer.setSingleShot(True)
        self._announcement_timer.timeout.connect(self._hide_announcement)
        self.setCentralWidget(central)

    def _build_track_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("trackPage")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(28, 20, 28, 20)
        outer.setSpacing(14)
        outer.addWidget(self._page_heading(
            "Tracken",
            "Erfasse Verkäufe automatisch aus dem gewählten Bildschirmbereich.",
        ))

        grid = QWidget()
        grid_layout = QHBoxLayout(grid)
        grid_layout.setContentsMargins(0, 0, 0, 0)
        grid_layout.setSpacing(14)

        self.hero_card = QFrame()
        self.hero_card.setObjectName("heroCard")
        hero_outer = QVBoxLayout(self.hero_card)
        hero_outer.setContentsMargins(0, 0, 0, 0)
        hero_outer.setSpacing(0)
        self.status_strip = QFrame()
        self.status_strip.setObjectName("statusStrip")
        self.status_strip.setProperty("state", "ready")
        self.status_strip.setFixedHeight(3)
        hero_outer.addWidget(self.status_strip)

        hero_content = QFrame()
        hero_content.setObjectName("heroContent")
        content_layout = QVBoxLayout(hero_content)
        content_layout.setContentsMargins(22, 20, 22, 20)
        content_layout.setSpacing(12)
        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        self.status_badge_frame = QFrame()
        self.status_badge_frame.setObjectName("statusBadge")
        self.status_badge_frame.setProperty("state", "ready")
        self.status_badge_frame.setFixedHeight(30)
        badge_layout = QHBoxLayout(self.status_badge_frame)
        badge_layout.setContentsMargins(12, 0, 13, 0)
        badge_layout.setSpacing(7)
        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("statusDot")
        self.status_dot.setProperty("state", "ready")
        self.status_dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_badge = QLabel("Bereit")
        self.status_badge.setObjectName("statusBadgeText")
        self.status_badge.setProperty("state", "ready")
        badge_layout.addWidget(self.status_dot)
        badge_layout.addWidget(self.status_badge)
        top_row.addWidget(self.status_badge_frame, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        top_row.addStretch(1)

        steps_widget = QWidget()
        steps_layout = QHBoxLayout(steps_widget)
        steps_layout.setContentsMargins(0, 0, 0, 0)
        steps_layout.setSpacing(4)
        self._step_circles = []
        self._step_labels = []
        self._step_lines = []
        for index, title in enumerate(("Bereich", "Start", "Erfassen")):
            step = QWidget()
            step_layout = QHBoxLayout(step)
            step_layout.setContentsMargins(0, 0, 0, 0)
            step_layout.setSpacing(6)
            circle = QLabel(str(index + 1))
            circle.setObjectName("stepCircle")
            circle.setProperty("state", "todo")
            circle.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label = QLabel(title)
            label.setObjectName("stepLabel")
            label.setProperty("state", "todo")
            step_layout.addWidget(circle)
            step_layout.addWidget(label)
            steps_layout.addWidget(step)
            self._step_circles.append(circle)
            self._step_labels.append(label)
            if index < 2:
                line = QFrame()
                line.setObjectName("stepLine")
                line.setProperty("state", "todo")
                line.setFixedSize(22, 2)
                steps_layout.addWidget(line, 0, Qt.AlignmentFlag.AlignVCenter)
                self._step_lines.append(line)
        top_row.addWidget(steps_widget, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        content_layout.addLayout(top_row)

        self.track_title = QLabel("Bereit zum Erfassen")
        self.track_title.setObjectName("trackTitle")
        content_layout.addWidget(self.track_title)
        self.track_description = QLabel(
            "Wähle den Bereich, in dem Whatnot den verkauften Artikel und den Preis anzeigt."
        )
        self.track_description.setObjectName("trackDescription")
        self.track_description.setWordWrap(True)
        self.track_description.setMinimumHeight(40)
        content_layout.addWidget(self.track_description)

        actions = QHBoxLayout()
        actions.setSpacing(9)
        self.start_button = QPushButton("Start")
        self.start_button.setObjectName("primaryButton")
        self.start_button.setMinimumSize(QSize(150, 50))
        self.start_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.start_button.clicked.connect(self._start_tracking)
        actions.addWidget(self.start_button)

        self.pause_button = QPushButton("Pausieren")
        self.pause_button.setObjectName("secondaryButton")
        self.pause_button.setMinimumSize(QSize(132, 44))
        self.pause_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.pause_button.clicked.connect(self._toggle_pause)
        actions.addWidget(self.pause_button)

        self.stop_button = QPushButton("Beenden")
        self.stop_button.setObjectName("dangerButton")
        self.stop_button.setMinimumSize(QSize(118, 44))
        self.stop_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.stop_button.clicked.connect(self._stop_tracking)
        actions.addWidget(self.stop_button)
        actions.addStretch(1)

        self.choose_area_button = QPushButton("Bereich auswählen")
        self.choose_area_button.setObjectName("quietButton")
        self.choose_area_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.choose_area_button.clicked.connect(self._choose_region)
        actions.addWidget(self.choose_area_button)
        content_layout.addLayout(actions)

        self.region_chip, self.region_summary = self._create_region_chip(
            "Kein Bildschirmbereich ausgewählt", "regionSummary"
        )
        content_layout.addWidget(self.region_chip, 0, Qt.AlignmentFlag.AlignLeft)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(10)
        self.session_time_value = self._stat_tile(
            stats_row, "Sitzungsdauer", "00:00:00", "Läuft nur während des Trackings"
        )
        self.session_sales_value = self._stat_tile(
            stats_row, "Verkäufe", "0", "Gespeichert in dieser Sitzung"
        )
        content_layout.addLayout(stats_row)
        hero_outer.addWidget(hero_content, 1)

        side = QWidget()
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(0, 0, 0, 0)
        side_layout.setSpacing(14)
        self.last_sale_panel = QFrame()
        self.last_sale_panel.setObjectName("lastSalePanel")
        self.last_sale_panel.setProperty("flash", "off")
        sale_layout = QVBoxLayout(self.last_sale_panel)
        sale_layout.setContentsMargins(20, 18, 20, 18)
        sale_layout.setSpacing(7)
        self.last_sale_heading = QLabel("ZULETZT GESPEICHERT")
        self.last_sale_heading.setObjectName("cardEyebrow")
        sale_layout.addWidget(self.last_sale_heading)
        self.sale_empty_label = QLabel("Noch keine Verkäufe in dieser Sitzung.")
        self.sale_empty_label.setObjectName("lastSaleHint")
        self.sale_empty_label.setWordWrap(True)
        sale_layout.addWidget(self.sale_empty_label, 1)
        self.sale_data_widget = QWidget()
        self.sale_data_widget.setObjectName("saleData")
        sale_data_layout = QVBoxLayout(self.sale_data_widget)
        sale_data_layout.setContentsMargins(0, 0, 0, 0)
        sale_data_layout.setSpacing(2)
        self.last_sale_label = QLabel("")
        self.last_sale_label.setObjectName("saleSpot")
        self.last_sale_label.setWordWrap(True)
        sale_data_layout.addWidget(self.last_sale_label)
        self.sale_price_label = QLabel("")
        self.sale_price_label.setObjectName("salePrice")
        sale_data_layout.addWidget(self.sale_price_label)
        self.sale_confidence_label = QLabel("")
        self.sale_confidence_label.setObjectName("confidenceChip")
        sale_data_layout.addWidget(self.sale_confidence_label, 0, Qt.AlignmentFlag.AlignLeft)
        sale_layout.addWidget(self.sale_data_widget, 1)
        self.sale_data_widget.hide()
        side_layout.addWidget(self.last_sale_panel, 1)

        self.output_card = QFrame()
        self.output_card.setObjectName("outputCard")
        output_layout = QVBoxLayout(self.output_card)
        output_layout.setContentsMargins(20, 18, 20, 18)
        output_layout.setSpacing(9)
        output_heading = QLabel("AUSGABE")
        output_heading.setObjectName("cardEyebrow")
        output_layout.addWidget(output_heading)
        self.output_path_card_label = QLabel("")
        self.output_path_card_label.setObjectName("outputPath")
        self.output_path_card_label.setWordWrap(True)
        output_layout.addWidget(self.output_path_card_label)
        format_row = QHBoxLayout()
        format_row.setSpacing(8)
        self.xlsx_format_tile = self._format_tile("Excel (.xlsx)", "Eine Datei pro Sitzung")
        self.csv_format_tile = self._format_tile("CSV", "Fortlaufend über Sitzungen")
        format_row.addWidget(self.xlsx_format_tile, 1)
        format_row.addWidget(self.csv_format_tile, 1)
        output_layout.addLayout(format_row)
        side_layout.addWidget(self.output_card, 1)

        grid_layout.addWidget(self.hero_card, 7)
        grid_layout.addWidget(side, 4)
        outer.addWidget(grid, 1)
        return page

    def _stat_tile(self, layout: QHBoxLayout, caption: str, value: str, hint: str) -> QLabel:
        tile = QFrame()
        tile.setObjectName("statTile")
        tile_layout = QVBoxLayout(tile)
        tile_layout.setContentsMargins(15, 11, 15, 11)
        tile_layout.setSpacing(2)
        caption_label = QLabel(caption.upper())
        caption_label.setObjectName("statLabel")
        value_label = QLabel(value)
        value_label.setObjectName("statValue")
        value_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        hint_label = QLabel(hint)
        hint_label.setObjectName("statHint")
        hint_label.setWordWrap(True)
        tile_layout.addWidget(caption_label)
        tile_layout.addWidget(value_label)
        tile_layout.addWidget(hint_label)
        tile.setMinimumWidth(130)
        layout.addWidget(tile, 1)
        return value_label

    def _format_tile(self, title: str, hint: str) -> QFrame:
        tile = QFrame()
        tile.setObjectName("formatTile")
        layout = QVBoxLayout(tile)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("formatTitle")
        hint_label = QLabel(hint)
        hint_label.setObjectName("formatHint")
        hint_label.setWordWrap(True)
        layout.addWidget(title_label)
        layout.addWidget(hint_label)
        return tile

    def _create_region_chip(self, text: str, label_name: str):
        chip = QFrame()
        chip.setObjectName("regionChip")
        chip.setProperty("hasRegion", "false")
        chip_layout = QHBoxLayout(chip)
        chip_layout.setContentsMargins(10, 4, 12, 4)
        chip_layout.setSpacing(7)
        icon_label = QLabel()
        icon_label.setObjectName("regionIcon")
        icon_label.setFixedSize(17, 17)
        icon_label.setPixmap(icon_pixmap("select", THEMES[self.theme_name]["accent_text"], 16))
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        chip_layout.addWidget(icon_label)
        label = QLabel(text)
        label.setObjectName(label_name)
        label.setWordWrap(False)
        chip_layout.addWidget(label)
        return chip, label

    def _build_screen_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("screenPage")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(28, 20, 28, 20)
        outer.setSpacing(14)
        outer.addWidget(self._page_heading(
            "Bildschirm",
            "Die Vorschau zeigt den Ausschnitt, den der Tracker tatsächlich verarbeitet.",
        ))

        self.preview_frame = QFrame()
        self.preview_frame.setObjectName("previewFrame")
        preview_layout = QVBoxLayout(self.preview_frame)
        preview_layout.setContentsMargins(18, 16, 18, 16)
        preview_layout.setSpacing(12)
        stage_header = QFrame()
        stage_header.setObjectName("stageHeader")
        stage_header_layout = QHBoxLayout(stage_header)
        stage_header_layout.setContentsMargins(0, 0, 0, 0)
        stage_header_layout.setSpacing(12)
        self.screen_region_chip, self.preview_region_label = self._create_region_chip(
            "Kein Bereich ausgewählt", "previewRegionLabel"
        )
        stage_header_layout.addWidget(self.screen_region_chip, 0, Qt.AlignmentFlag.AlignLeft)
        stage_header_layout.addStretch(1)
        self.live_badge = QFrame()
        self.live_badge.setObjectName("liveBadge")
        self.live_badge.setProperty("state", "idle")
        live_layout = QHBoxLayout(self.live_badge)
        live_layout.setContentsMargins(10, 5, 10, 5)
        live_layout.setSpacing(7)
        self.live_dot = QLabel("●")
        self.live_dot.setObjectName("liveDot")
        self.preview_live_label = QLabel("Keine Vorschau")
        self.preview_live_label.setObjectName("liveLabel")
        self.preview_live_label.setProperty("state", "idle")
        live_layout.addWidget(self.live_dot)
        live_layout.addWidget(self.preview_live_label)
        stage_header_layout.addWidget(self.live_badge, 0, Qt.AlignmentFlag.AlignRight)
        preview_layout.addWidget(stage_header)

        self.preview_label = PreviewLabel()
        self.preview_label.setMinimumHeight(350)
        self.preview_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        preview_layout.addWidget(self.preview_label, 1)
        outer.addWidget(self.preview_frame, 1)

        bottom_row = QHBoxLayout()
        self.preview_help = QLabel(
            "Im Leerlauf etwa alle 1,4 s aktualisiert; während des Trackings im Takt des Prüfintervalls."
        )
        self.preview_help.setObjectName("screenHint")
        self.preview_help.setWordWrap(True)
        bottom_row.addWidget(self.preview_help, 1)
        self.preview_choose_button = QPushButton("Bereich auswählen")
        self.preview_choose_button.setObjectName("secondaryButton")
        self.preview_choose_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.preview_choose_button.clicked.connect(self._choose_region)
        bottom_row.addWidget(self.preview_choose_button)
        outer.addLayout(bottom_row)
        return page

    def _create_settings_group(self, title: str, description: str, icon_name: str):
        group = QFrame()
        group.setObjectName("settingsGroup")
        group_layout = QVBoxLayout(group)
        group_layout.setContentsMargins(20, 17, 20, 17)
        group_layout.setSpacing(0)
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(11)
        icon_label = QLabel()
        icon_label.setObjectName("groupIcon")
        icon_label.setFixedSize(34, 34)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setProperty("iconName", icon_name)
        icon_label.setPixmap(icon_pixmap(icon_name, THEMES[self.theme_name]["accent_text"], 17))
        header.addWidget(icon_label)
        title_label = QLabel(title)
        title_label.setObjectName("groupTitle")
        header.addWidget(title_label, 1)
        group_layout.addLayout(header)
        description_label = QLabel(description)
        description_label.setObjectName("groupDescription")
        description_label.setWordWrap(True)
        description_label.setContentsMargins(45, 5, 0, 8)
        group_layout.addWidget(description_label)
        return group, group_layout, icon_label

    def _add_settings_row(self, layout: QVBoxLayout, title: str, hint: str, control: QWidget) -> None:
        if layout.count() > 2:
            separator = QFrame()
            separator.setObjectName("settingsSeparator")
            layout.addWidget(separator)
        row = QWidget()
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(0, 9, 0, 9)
        row_layout.setSpacing(14)
        text_block = QVBoxLayout()
        text_block.setContentsMargins(0, 0, 0, 0)
        text_block.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("rowLabel")
        hint_label = QLabel(hint)
        hint_label.setObjectName("settingsHint")
        hint_label.setWordWrap(True)
        text_block.addWidget(title_label)
        text_block.addWidget(hint_label)
        row_layout.addLayout(text_block, 1)
        row_layout.addWidget(control, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(row)

    def _build_settings_page(self) -> QWidget:
        page = QWidget()
        page.setObjectName("settingsPage")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(28, 18, 28, 16)
        outer.setSpacing(12)
        outer.addWidget(self._page_heading(
            "Einstellungen",
            "Erfassung, Ausgabe und Darstellung. Änderungen gelten für dieses Windows-Benutzerkonto.",
        ))

        self.settings_scroll = QScrollArea()
        self.settings_scroll.setObjectName("settingsScroll")
        self.settings_scroll.setWidgetResizable(True)
        self.settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
        contents = QWidget()
        contents.setObjectName("scrollContents")
        groups_layout = QVBoxLayout(contents)
        groups_layout.setContentsMargins(0, 0, 4, 8)
        groups_layout.setSpacing(12)
        self.settings_group_icons = []

        capture_group, capture_layout, capture_icon = self._create_settings_group(
            "Erfassung", "Bereich und Prüfintervall sind während des Trackings gesperrt.", "select"
        )
        self.settings_group_icons.append((capture_icon, "select"))
        region_control = QWidget()
        region_control_layout = QHBoxLayout(region_control)
        region_control_layout.setContentsMargins(0, 0, 0, 0)
        region_control_layout.setSpacing(8)
        self.settings_region_label = QLabel("Kein Bereich")
        self.settings_region_label.setObjectName("settingsValue")
        self.settings_region_label.setMinimumWidth(125)
        region_control_layout.addWidget(self.settings_region_label)
        self.settings_choose_button = QPushButton("Bereich auswählen")
        self.settings_choose_button.setObjectName("secondaryButton")
        self.settings_choose_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.settings_choose_button.clicked.connect(self._choose_region)
        region_control_layout.addWidget(self.settings_choose_button)
        self._add_settings_row(
            capture_layout,
            "Bildschirmbereich",
            "Wird auf dem Bildschirm gewählt, auf dem das Hauptfenster gerade liegt.",
            region_control,
        )

        interval_control = QWidget()
        interval_layout = QHBoxLayout(interval_control)
        interval_layout.setContentsMargins(0, 0, 0, 0)
        self.interval_spin = QDoubleSpinBox()
        self.interval_spin.setObjectName("intervalSpin")
        self.interval_spin.setRange(0.25, 10.0)
        self.interval_spin.setSingleStep(0.25)
        self.interval_spin.setDecimals(2)
        self.interval_spin.setSuffix(" s")
        self.interval_spin.setToolTip("Zeit zwischen zwei Bildschirmaufnahmen")
        self.interval_spin.setValue(float(self.config["capture"].get("interval_seconds", 1.0)))
        self.interval_spin.valueChanged.connect(self._save_interval)
        interval_layout.addWidget(self.interval_spin)
        self._add_settings_row(
            capture_layout,
            "Prüfintervall",
            "Zeit zwischen zwei Aufnahmen, von 0,25 bis 10 Sekunden.",
            interval_control,
        )
        groups_layout.addWidget(capture_group)

        output_group, output_layout, output_icon = self._create_settings_group(
            "Ausgabe", "Excel und CSV werden gemeinsam in diesen Ordner geschrieben.", "folder"
        )
        self.settings_group_icons.append((output_icon, "folder"))
        output_control = QWidget()
        output_control_layout = QHBoxLayout(output_control)
        output_control_layout.setContentsMargins(0, 0, 0, 0)
        output_control_layout.setSpacing(8)
        self.output_path_edit = QLineEdit()
        self.output_path_edit.setObjectName("outputPathEdit")
        self.output_path_edit.setReadOnly(True)
        self.output_path_edit.setMinimumWidth(260)
        output_control_layout.addWidget(self.output_path_edit, 1)
        self.output_browse_button = QPushButton("Ändern …")
        self.output_browse_button.setObjectName("secondaryButton")
        self.output_browse_button.clicked.connect(self._choose_output_folder)
        output_control_layout.addWidget(self.output_browse_button)
        self._add_settings_row(
            output_layout,
            "Excel- und CSV-Ordner",
            "Der Ordner ist während des Trackings gesperrt.",
            output_control,
        )
        output_notes = QLabel(
            "Excel: eine Datei pro Start–Beenden-Sitzung; Pause und Fortsetzen schreiben in dieselbe Datei. "
            "CSV: fortlaufend über alle Sitzungen. Ergebnisse bleiben beim Aktualisieren der App erhalten."
        )
        output_notes.setObjectName("settingsHint")
        output_notes.setWordWrap(True)
        output_notes.setContentsMargins(45, 0, 0, 2)
        output_layout.addWidget(output_notes)
        groups_layout.addWidget(output_group)

        appearance_group, appearance_layout, appearance_icon = self._create_settings_group(
            "Darstellung", "Gilt für dieses Windows-Benutzerkonto.", "sun"
        )
        self.settings_group_icons.append((appearance_icon, "sun"))
        theme_control = QFrame()
        theme_control.setObjectName("themeSegment")
        theme_control.setFixedSize(104, 48)
        theme_layout = QHBoxLayout(theme_control)
        theme_layout.setContentsMargins(4, 4, 4, 4)
        theme_layout.setSpacing(4)
        self.theme_indicator = QFrame(theme_control)
        self.theme_indicator.setObjectName("themeSegmentIndicator")
        self.theme_indicator.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.theme_indicator.lower()
        self.theme_light_button = QPushButton()
        self.theme_dark_button = QPushButton()
        self._theme_group = QButtonGroup(self)
        self._theme_group.setExclusive(True)
        for button, name, label in (
            (self.theme_light_button, "light", "Hellmodus"),
            (self.theme_dark_button, "dark", "Dunkelmodus"),
        ):
            button.setObjectName("segmentButton")
            button.setCheckable(True)
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            button.setFixedSize(38, 38)
            button.setIconSize(QSize(20, 20))
            button.setAccessibleName(label)
            button.setToolTip(label)
            self._theme_group.addButton(button)
            button.clicked.connect(lambda _checked=False, value=name: self._set_theme(value))
            theme_layout.addWidget(button)
        theme_layout.insertStretch(0, 1)
        theme_layout.addStretch(1)
        self.theme_dark_button.setChecked(self.theme_name == "dark")
        self.theme_light_button.setChecked(self.theme_name == "light")
        self._add_settings_row(
            appearance_layout, "Design", "Zwischen den Darstellungen wechseln.", theme_control
        )

        motion_control = QWidget()
        motion_layout = QHBoxLayout(motion_control)
        motion_layout.setContentsMargins(0, 0, 0, 0)
        self.reduce_motion_switch = MotionSwitch()
        self.reduce_motion_checkbox = self.reduce_motion_switch
        self.reduce_motion_switch.setChecked(bool(self.config["ui"].get("reduce_motion", False)))
        self.reduce_motion_switch.toggled.connect(self._save_reduce_motion)
        motion_layout.addWidget(self.reduce_motion_switch)
        self._add_settings_row(
            appearance_layout,
            "Bewegung reduzieren",
            "Schaltet Seitenwechsel und Navigationsbewegung ab. Die Inhalte bleiben gleich.",
            motion_control,
        )
        groups_layout.addWidget(appearance_group)

        updates_group, updates_layout, updates_icon = self._create_settings_group(
            "Software-Updates", "Updates werden über HTTPS geprüft und vor der Installation verifiziert.", "refresh"
        )
        self.settings_group_icons.append((updates_icon, "refresh"))
        update_control = QWidget()
        update_layout = QHBoxLayout(update_control)
        update_layout.setContentsMargins(0, 0, 0, 0)
        update_layout.setSpacing(10)
        self.update_status_label = QLabel("")
        self.update_status_label.setObjectName("updatesStatus")
        self.update_status_label.setWordWrap(True)
        update_layout.addWidget(self.update_status_label, 1)
        self.update_check_button = QPushButton("Nach Updates suchen")
        self.update_check_button.setObjectName("updateCheckButton")
        self.update_check_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.update_check_button.clicked.connect(self._check_for_updates)
        update_layout.addWidget(self.update_check_button)
        self._add_settings_row(
            updates_layout,
            "Update-Kanal",
            "Manuelle Suche jederzeit; ein Start-Hinweis erscheint, sobald der Release-Feed eingerichtet ist.",
            update_control,
        )
        groups_layout.addWidget(updates_group)

        note = QLabel(
            "Einstellungen und Ausgabepfade werden für dein Windows-Benutzerkonto gespeichert. "
            "Die Dateien im Ergebnisordner werden nicht durch App-Updates ersetzt."
        )
        note.setObjectName("bodyCopy")
        note.setWordWrap(True)
        note.setContentsMargins(3, 3, 3, 5)
        groups_layout.addWidget(note)
        groups_layout.addStretch(1)
        self.settings_scroll.setWidget(contents)
        outer.addWidget(self.settings_scroll, 1)
        return page

    def _make_property_refresh(self, widget: QWidget, name: str, value) -> None:
        widget.setProperty(name, value)
        style = widget.style()
        style.unpolish(widget)
        style.polish(widget)
        widget.update()

    def _update_step_progress(self) -> None:
        region = bool(self.config.get("capture", {}).get("region"))
        state = self._tracking_state
        if state == "ready":
            values = ["done", "current", "todo"] if region else ["current", "todo", "todo"]
        elif state in ("running", "paused"):
            values = ["done", "done", "current"]
        elif state == "stopping":
            values = ["done", "done", "done"]
        elif state == "error":
            values = ["done", "done", "error"]
        else:
            values = ["current", "todo", "todo"]
        for index, value in enumerate(values):
            circle = self._step_circles[index]
            label = self._step_labels[index]
            circle.setText("✓" if value == "done" else "!" if value == "error" else str(index + 1))
            self._make_property_refresh(circle, "state", value)
            self._make_property_refresh(label, "state", value)
            if index < len(self._step_lines):
                self._make_property_refresh(
                    self._step_lines[index], "state", "done" if value == "done" else "todo"
                )

    def _apply_tabular_numerals(self) -> None:
        """Use Nunito's OpenType tabular figures for values that change over time."""
        for label in (
            self.session_time_value, self.session_sales_value, self.sale_price_label,
            self.region_summary, self.preview_region_label, self.settings_region_label,
            self.interval_spin,
        ):
            font = label.font()
            try:
                font.setFeature(QFont.Tag.fromString("tnum"), 1)
            except (AttributeError, TypeError, ValueError):
                # PySide6/Qt 6.12 supports OpenType feature tags; this fallback
                # keeps source-only development usable with older system Qt.
                continue
            label.setFont(font)

    def _refresh_icons(self) -> None:
        tokens = THEMES[self.theme_name]
        ink = tokens["accent_ink"]
        muted = tokens["muted"]
        text = tokens["text"]
        for index, button in enumerate(self.nav_buttons):
            icon_name = ("target", "monitor", "sliders")[index]
            button.setIcon(icon(icon_name, tokens["accent_text"] if button.isChecked() else muted, 20))
        self.theme_light_header_button.setIcon(
            icon("sun", ink if self.theme_name == "light" else muted, 18)
        )
        self.theme_dark_header_button.setIcon(
            icon("moon", ink if self.theme_name == "dark" else muted, 18)
        )
        self.theme_light_button.setIcon(
            icon("sun", ink if self.theme_name == "light" else muted, 18)
        )
        self.theme_dark_button.setIcon(
            icon("moon", ink if self.theme_name == "dark" else muted, 18)
        )
        self.start_button.setIcon(icon("play", ink, 20))
        self.pause_button.setIcon(icon("play" if self._tracking_state == "paused" else "pause", text, 19))
        self.stop_button.setIcon(icon("stop", tokens["danger"], 18))
        for button in (self.choose_area_button, self.preview_choose_button, self.settings_choose_button):
            button.setIcon(icon("select", tokens["accent_text"], 18))
        self.output_browse_button.setIcon(icon("folder", tokens["accent_text"], 18))
        self.open_folder_button.setIcon(icon("folder", tokens["accent_text"], 18))
        self.update_check_button.setIcon(icon("refresh", tokens["accent_text"], 18))
        self.update_check_button.setIconSize(QSize(18, 18))
        for label, icon_name in self.settings_group_icons:
            label.setPixmap(icon_pixmap(icon_name, tokens["accent_text"], 17))
        for chip in (self.region_chip, self.screen_region_chip):
            image = chip.findChild(QLabel, "regionIcon")
            if image is not None:
                image.setPixmap(icon_pixmap("select", tokens["accent_text"], 16))
        self.reduce_motion_switch.set_colors(
            tokens["surface_alt"], tokens["border_strong"], tokens["muted"],
            tokens["accent"], tokens["focus"],
        )
        self._apply_tabular_numerals()

    def _page_heading(self, title: str, subtitle: str) -> QWidget:
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        title_label = QLabel(title)
        title_label.setObjectName("pageTitle")
        layout.addWidget(title_label)
        subtitle_label = QLabel(subtitle)
        subtitle_label.setObjectName("pageSubtitle")
        subtitle_label.setWordWrap(True)
        layout.addWidget(subtitle_label)
        return block

    def _reduce_motion(self) -> bool:
        return bool(self.config.get("ui", {}).get("reduce_motion", False))

    def _show_page(self, index: int) -> None:
        if index < 0 or index >= self.stack.count():
            return
        self._active_page = index
        self.stack.setCurrentIndex(index)
        self.nav_buttons[index].setChecked(True)
        self._animate_nav_indicator(index)
        self._fade_in_page(self.stack.currentWidget())
        self._update_preview_mode()

    def _fade_in_page(self, page: QWidget) -> None:
        """Short opacity fade for the newly shown page; skipped when motion is reduced."""
        self._stop_page_fade()
        if self._reduce_motion():
            return
        effect = QGraphicsOpacityEffect(page)
        effect.setOpacity(0.0)
        page.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(PAGE_FADE_MS)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(lambda: self._clear_page_effect(page))
        self._page_animation = animation
        self._faded_page = page
        animation.start()

    def _stop_page_fade(self) -> None:
        if self._page_animation is not None:
            self._page_animation.stop()
            self._page_animation.deleteLater()
            self._page_animation = None
        if self._faded_page is not None:
            self._faded_page.setGraphicsEffect(None)
            self._faded_page = None

    def _clear_page_effect(self, page: QWidget) -> None:
        page.setGraphicsEffect(None)
        if self._faded_page is page:
            self._faded_page = None

    def _fit_navigation_tabs(self) -> None:
        """Give every tab the width needed by the widest icon/label pair.

        The long German label was clipped because the three tabs shared a
        fixed 360 px pill. Measure Qt's actual styled size hints after
        icons and the application font are applied, then use the same
        width for all tabs. The indicator already animates to each button's
        geometry, so it follows the resulting width without hard-coded
        animation offsets.
        """
        if not self.nav_buttons:
            return

        for button in self.nav_buttons:
            button.ensurePolished()
        tab_width = max(
            NAV_BUTTON_MIN_WIDTH,
            max(button.sizeHint().width() for button in self.nav_buttons)
            + NAV_BUTTON_SIZE_GUTTER,
        )
        for button in self.nav_buttons:
            button.setFixedWidth(tab_width)

        layout = self.nav_bar.layout()
        margins = layout.contentsMargins()
        spacing = max(0, layout.spacing())
        # Account for the 1 px stylesheet border on each side of the pill.
        self.nav_bar.setFixedWidth(
            len(self.nav_buttons) * tab_width
            + max(0, len(self.nav_buttons) - 1) * spacing
            + margins.left() + margins.right()
            + 2
        )

    def _position_nav_indicator(self) -> None:
        if not self.nav_buttons:
            return
        self._animate_nav_indicator(self._active_page, initial=True)

    def _animate_nav_indicator(self, index: int, initial: bool = False) -> None:
        if not self.nav_buttons:
            return
        button = self.nav_buttons[index]
        rect = button.geometry().adjusted(0, 0, 0, 0)
        reduce_motion = self._reduce_motion()
        if initial or reduce_motion or self.nav_indicator.geometry().isNull():
            self.nav_indicator.setGeometry(rect)
            self.nav_indicator.lower()
            return
        if self._nav_animation is not None:
            self._nav_animation.stop()
            self._nav_animation.deleteLater()
        animation = QPropertyAnimation(self.nav_indicator, b"geometry", self)
        animation.setDuration(NAV_SLIDE_MS)
        animation.setStartValue(self.nav_indicator.geometry())
        animation.setEndValue(rect)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._nav_animation = animation
        animation.start()

    def _position_theme_indicator(self) -> None:
        self._animate_theme_indicator(initial=True)

    def _animate_theme_indicator(self, initial: bool = False) -> None:
        if not hasattr(self, "theme_indicator") or not hasattr(self, "theme_dark_button"):
            return
        button = self.theme_dark_button if self.theme_name == "dark" else self.theme_light_button
        rect = button.geometry().adjusted(0, 0, 0, 0)
        if initial or self._reduce_motion() or self.theme_indicator.geometry().isNull():
            self.theme_indicator.setGeometry(rect)
            self.theme_indicator.lower()
            return
        if self._theme_animation is not None:
            self._theme_animation.stop()
            self._theme_animation.deleteLater()
        animation = QPropertyAnimation(self.theme_indicator, b"geometry", self)
        animation.setDuration(NAV_SLIDE_MS)
        animation.setStartValue(self.theme_indicator.geometry())
        animation.setEndValue(rect)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._theme_animation = animation
        animation.start()

    def _apply_theme(self) -> None:
        self.setStyleSheet(build_stylesheet(self.theme_name, self._font_family))
        self.theme_dark_button.setChecked(self.theme_name == "dark")
        self.theme_light_button.setChecked(self.theme_name == "light")
        self.theme_dark_header_button.setChecked(self.theme_name == "dark")
        self.theme_light_header_button.setChecked(self.theme_name == "light")
        self._refresh_icons()
        self._animate_nav_indicator(self._active_page, initial=self.nav_indicator.geometry().isNull())
        self._animate_theme_indicator(initial=self.theme_indicator.geometry().isNull())

    def _set_theme(self, name: str) -> None:
        if name not in THEMES:
            return
        if name == self.theme_name:
            self._apply_theme()
            return
        self.theme_name = name
        self.config.setdefault("ui", {})["theme"] = name
        self._save_config()
        self._apply_theme()
        self._announce("Darstellung: " + ("Hell" if name == "light" else "Dunkel"), "info")

    def _save_config(self) -> bool:
        try:
            persist_config(self.config_path, self.config)
            return True
        except Exception as exc:
            QMessageBox.warning(self, "Einstellungen konnten nicht gespeichert werden", str(exc))
            return False

    def _save_interval(self, value: float) -> None:
        self.config.setdefault("capture", {})["interval_seconds"] = float(value)
        self._save_config()

    def _save_reduce_motion(self, enabled: bool) -> None:
        self.config.setdefault("ui", {})["reduce_motion"] = bool(enabled)
        self._save_config()
        if enabled:
            self._stop_page_fade()
            if self._nav_animation is not None:
                self._nav_animation.stop()
                self._nav_animation.deleteLater()
                self._nav_animation = None
            if self._theme_animation is not None:
                self._theme_animation.stop()
                self._theme_animation.deleteLater()
                self._theme_animation = None
            if self._footer_animation is not None:
                self._footer_animation.stop()
                self._footer_animation.deleteLater()
                self._footer_animation = None
            self._footer_opacity_effect.setOpacity(1.0 if self.footer_message.text() else 0.0)
        self._animate_nav_indicator(self._active_page)
        self._animate_theme_indicator()
        self._announce("Bewegung reduziert." if enabled else "Bewegung aktiviert.", "info")

    def _refresh_region_labels(self) -> None:
        region = self.config.get("capture", {}).get("region")
        if region and len(region) == 4:
            x, y, width, height = (int(value) for value in region)
            label = f"Bereich: {width} × {height} px"
            settings_label = f"{width} × {height} px"
            has_region = "true"
        else:
            label = "Kein Bildschirmbereich ausgewählt"
            settings_label = "Kein Bereich"
            has_region = "false"
        self.region_summary.setText(label)
        self.preview_region_label.setText(label.replace("Bildschirmbereich", "Bereich"))
        self.settings_region_label.setText(settings_label)
        self._make_property_refresh(self.region_chip, "hasRegion", has_region)
        self._make_property_refresh(self.screen_region_chip, "hasRegion", has_region)
        self.region_summary.setToolTip(label)
        self.preview_region_label.setToolTip(label)

    def _refresh_controls(self) -> None:
        state = self._tracking_state
        running = state in ("running", "paused", "stopping")
        for badge_widget in (self.status_badge_frame, self.status_dot, self.status_badge):
            self._make_property_refresh(badge_widget, "state", state)
        self._make_property_refresh(self.status_strip, "state", state)
        self.status_badge.setText({
            "ready": "Bereit", "running": "Läuft", "paused": "Pausiert",
            "stopping": "Beendet …", "error": "Fehler",
        }.get(state, "Bereit"))

        self.start_button.setVisible(not running)
        self.start_button.setEnabled(not (state == "error" and self._worker is not None and self._worker.isRunning()))
        self.pause_button.setVisible(state in ("running", "paused"))
        self.stop_button.setVisible(state in ("running", "paused", "stopping"))
        self.pause_button.setText("Fortsetzen" if state == "paused" else "Pausieren")
        self.stop_button.setText("Beenden …" if state == "stopping" else "Beenden")
        self.pause_button.setEnabled(state in ("running", "paused"))
        self.stop_button.setEnabled(state in ("running", "paused"))

        area_enabled = not running
        for button in (self.choose_area_button, self.preview_choose_button, self.settings_choose_button):
            button.setEnabled(area_enabled)
        self.interval_spin.setEnabled(area_enabled)
        self.output_browse_button.setEnabled(area_enabled)
        self.reduce_motion_switch.setEnabled(True)

        text = {
            "ready": (
                "Bereit zum Erfassen",
                "Wähle den Bereich, in dem Whatnot den verkauften Artikel und den Preis anzeigt.",
            ),
            "running": (
                "Tracking läuft",
                "Der ausgewählte Bereich wird regelmäßig gelesen. Pausiere oder beende den Lauf jederzeit.",
            ),
            "paused": (
                "Tracking pausiert",
                "Es werden keine neuen Aufnahmen oder Erkennungen verarbeitet. Fortsetzen, wenn du bereit bist.",
            ),
            "stopping": (
                "Tracking wird beendet",
                "Der aktuelle OCR-Schritt wird sicher abgeschlossen.",
            ),
            "error": (
                "Tracking konnte nicht fortgesetzt werden",
                self._last_worker_error or "Prüfe die Einstellungen und versuche es erneut.",
            ),
        }.get(state, ("Bereit zum Erfassen", "Wähle zuerst den Bildschirmbereich aus."))
        self.track_title.setText(text[0])
        self.track_description.setText(text[1])
        self._make_property_refresh(self.track_description, "state", "error" if state == "error" else "normal")
        self._update_step_progress()
        self._refresh_icons()
        self._update_preview_mode()

    def _choose_region(self) -> None:
        if self._tracking_state in ("running", "paused", "stopping"):
            return
        try:
            selected_screen = self.screen()
            result = select_region(
                self, screen=selected_screen, reduce_motion=self._reduce_motion(), theme_name=self.theme_name
            )
        except Exception as exc:
            QMessageBox.critical(self, "Bereichsauswahl fehlgeschlagen", str(exc))
            return
        if result is None:
            self._announce("Bereichsauswahl abgebrochen.", "warn")
            return

        region, monitor_number = result
        self.config.setdefault("capture", {})["region"] = [int(value) for value in region]
        self.config["capture"]["monitor"] = int(monitor_number)
        self._save_config()
        self._refresh_region_labels()
        self._refresh_controls()
        self._last_preview = None
        self.preview_label.show_hint("Vorschau wird geladen …")
        self._announce("Bildschirmbereich gespeichert.", "ok")
        self._capture_idle_preview()

    def _start_tracking(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        region = self.config.get("capture", {}).get("region")
        if not region:
            self._choose_region()
            region = self.config.get("capture", {}).get("region")
            if not region:
                return

        self._last_worker_error = None
        self._tracking_state = "running"
        self._sale_count = 0
        self.session_sales_value.setText("0")
        self._reset_sale_view()
        self._refresh_controls()
        self._announce("Tracking gestartet.", "ok")

        self._worker = TrackerWorker(copy.deepcopy(self.config), self)
        self._worker.preview_ready.connect(self._on_preview_ready)
        self._worker.text_read.connect(self._on_text_read)
        self._worker.sale_saved.connect(self._on_sale_saved)
        self._worker.error_occurred.connect(self._on_worker_error)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker.start()
        self._start_session_clock()

    def _toggle_pause(self) -> None:
        if self._worker is None or not self._worker.isRunning():
            return
        if self._tracking_state == "running":
            self._worker.pause()
            self._tracking_state = "paused"
            self._freeze_session_clock()
            self._announce("Tracking pausiert.", "warn")
        elif self._tracking_state == "paused":
            self._worker.resume()
            self._tracking_state = "running"
            self._resume_session_clock()
            self._announce("Tracking fortgesetzt.", "ok")
        self._refresh_controls()

    def _stop_tracking(self) -> None:
        if self._worker is None or not self._worker.isRunning():
            return
        self._tracking_state = "stopping"
        self._refresh_controls()
        self._announce("Tracking wird beendet …", "warn")
        self._worker.stop()

    # Session clock: counts only while tracking runs; a pause stops it.
    def _start_session_clock(self) -> None:
        self._session_elapsed = 0.0
        self._segment_started = None
        self._resume_session_clock()

    def _resume_session_clock(self) -> None:
        if self._segment_started is None:
            self._segment_started = time.monotonic()
        self._session_timer.start()
        self._refresh_session_clock()

    def _freeze_session_clock(self) -> None:
        if self._segment_started is not None:
            self._session_elapsed += time.monotonic() - self._segment_started
            self._segment_started = None
        self._session_timer.stop()
        self._refresh_session_clock()

    def _refresh_session_clock(self) -> None:
        elapsed = self._session_elapsed
        if self._segment_started is not None:
            elapsed += time.monotonic() - self._segment_started
        self.session_time_value.setText(format_duration(elapsed))

    def _on_preview_ready(self, image) -> None:
        self._last_preview = image
        self._last_preview_at = time.monotonic()
        self.preview_label.set_image(image)
        self._update_preview_mode()

    def _on_text_read(self, _text: str) -> None:
        # OCR text is intentionally not shown by default; only the actionable
        # preview and a saved-sale confirmation appear in the main UI.
        return

    def _on_sale_saved(self, record) -> None:
        self.sale_empty_label.hide()
        self.sale_data_widget.show()
        self.last_sale_label.setText(str(record.spot or "Unbekannter Spot"))
        if record.price is None:
            self.sale_price_label.setText("Preis nicht erkannt")
            self._make_property_refresh(self.sale_price_label, "state", "missing")
        else:
            self.sale_price_label.setText(format_price(record.price))
            self._make_property_refresh(self.sale_price_label, "state", "normal")

        confidence = str(getattr(record, "confidence", "") or "").strip().lower()
        confidence_state = "high" if confidence in ("hoch", "high") else "medium" if confidence in ("mittel", "medium") else "normal"
        confidence_label = {"hoch": "Hoch", "high": "Hoch", "mittel": "Mittel", "medium": "Mittel", "niedrig": "Niedrig", "low": "Niedrig"}.get(confidence, confidence.title() or "Nicht bewertet")
        self.sale_confidence_label.setText("Sicherheit: " + confidence_label)
        self._make_property_refresh(self.sale_confidence_label, "state", confidence_state)

        self._sale_count += 1
        self.session_sales_value.setText(str(self._sale_count))
        self._set_sale_flash(True)
        self._flash_timer.start(SALE_FLASH_MS)
        self._announce("Verkauf gespeichert – Excel und CSV wurden aktualisiert.", "ok")

    def _reset_sale_view(self) -> None:
        self._sale_count = 0
        self.session_sales_value.setText("0")
        self.sale_empty_label.show()
        self.sale_data_widget.hide()
        self.last_sale_label.clear()
        self.sale_price_label.clear()
        self.sale_confidence_label.clear()
        self._set_sale_flash(False)

    def _set_sale_flash(self, on: bool) -> None:
        """Highlight the last-sale card border briefly; no glow or motion."""
        self.last_sale_panel.setProperty("flash", "on" if on else "off")
        self.last_sale_panel.style().unpolish(self.last_sale_panel)
        self.last_sale_panel.style().polish(self.last_sale_panel)

    def _on_worker_error(self, message: str) -> None:
        self._last_worker_error = message
        self._tracking_state = "error"
        self._refresh_controls()
        self._announce("Tracking-Fehler. Details werden angezeigt.", "err")
        QMessageBox.critical(self, "Tracking-Fehler", message)

    def _on_worker_finished(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.deleteLater()
        self._freeze_session_clock()
        if self._tracking_state != "error":
            self._tracking_state = "ready"
            self._announce("Tracking beendet.", "ok")
        self._refresh_controls()
        self._update_preview_mode()

    def _update_preview_mode(self) -> None:
        region = self.config.get("capture", {}).get("region")
        state = self._tracking_state
        if not region:
            label, live_state = "Keine Vorschau", "idle"
        elif state == "paused":
            label, live_state = "Vorschau pausiert", "idle"
        elif state == "running":
            label, live_state = "Live-Vorschau", "live"
        elif state == "stopping":
            label, live_state = "Tracking wird beendet", "idle"
        elif state == "error":
            label = "Vorschau bereit" if self._last_preview is not None else "Vorschau nicht verfügbar"
            live_state = "idle"
        else:
            label = "Vorschau aktualisiert" if self._last_preview is not None else "Vorschau bereit"
            live_state = "live" if self._active_page == 1 and self._last_preview is not None else "idle"
        self.preview_live_label.setText(label)
        self._make_property_refresh(self.live_badge, "state", live_state)
        self._make_property_refresh(self.preview_live_label, "state", live_state)

        if self._active_page == 1 and region and state == "ready":
            self._preview_timer.start()
            if self._last_preview is None:
                self._capture_idle_preview()
        else:
            self._preview_timer.stop()
        if not region:
            self.preview_label.show_hint(
                "Kein Bereich ausgewählt.\nWähle zuerst den Bildschirmbereich aus, den der Tracker lesen soll."
            )
        elif state == "paused" and self._last_preview is None:
            self.preview_label.show_hint("Tracking pausiert. Die Bildschirmaufnahme ist angehalten.")

    def _capture_idle_preview(self) -> None:
        if self._active_page != 1 or self._tracking_state != "ready":
            return
        region = self.config.get("capture", {}).get("region")
        if not region:
            self.preview_label.show_hint(
                "Noch kein Bereich ausgewählt. Wähle zuerst den Whatnot-Bereich aus."
            )
            return
        from tracker.capture import ScreenCapture

        capture = None
        try:
            capture = ScreenCapture(
                region=region,
                monitor=self.config.get("capture", {}).get("monitor", 1),
            )
            image = capture.grab()
            self._last_preview = pil_to_qimage(image, (1280, 720))
            self._last_preview_at = time.monotonic()
            self.preview_label.set_image(self._last_preview)
            self.preview_live_label.setText("Vorschau aktualisiert")
            self._make_property_refresh(self.live_badge, "state", "live")
            self._make_property_refresh(self.preview_live_label, "state", "live")
        except Exception as exc:
            self._last_preview = None
            self.preview_label.show_hint(
                "Vorschau derzeit nicht verfügbar.\n"
                "Prüfe die Bildschirmberechtigung oder wähle den Bereich erneut.\n\n"
                f"Details: {exc}"
            )
            self.preview_live_label.setText("Vorschau nicht verfügbar")
            self._make_property_refresh(self.live_badge, "state", "idle")
            self._make_property_refresh(self.preview_live_label, "state", "idle")
        finally:
            if capture is not None:
                capture.close()

    def _update_output_label(self) -> None:
        xlsx_path = Path(self.config.get("output", {}).get("xlsx_path", "Ergebnisse/ergebnisse.xlsx"))
        output_directory = xlsx_path.parent
        path_text = str(output_directory)
        self.output_path_edit.setText(path_text)
        self.output_path_edit.setToolTip(path_text)
        self.output_path_card_label.setText(path_text)
        self.output_path_card_label.setToolTip(path_text)

    def _choose_output_folder(self) -> None:
        current = Path(self.config.get("output", {}).get("xlsx_path", "Ergebnisse/ergebnisse.xlsx"))
        initial_directory = current.parent
        initial_directory.mkdir(parents=True, exist_ok=True)
        selected = QFileDialog.getExistingDirectory(
            self,
            "Ordner für Excel- und CSV-Dateien auswählen",
            str(initial_directory),
            QFileDialog.Option.ShowDirsOnly,
        )
        if not selected:
            return
        directory = Path(selected)
        self.config.setdefault("output", {})["xlsx_path"] = str(directory / "ergebnisse.xlsx")
        self.config["output"]["csv_path"] = str(directory / "ergebnisse.csv")
        self._save_config()
        self._update_output_label()
        self._announce("Ausgabeordner gespeichert.", "ok")

    def _open_output_folder(self) -> None:
        xlsx_path = Path(self.config.get("output", {}).get("xlsx_path", "Ergebnisse/ergebnisse.xlsx"))
        directory = xlsx_path.parent
        try:
            directory.mkdir(parents=True, exist_ok=True)
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(directory.resolve()))):
                raise OSError("Der Ordner konnte vom System nicht geöffnet werden.")
        except Exception as exc:
            QMessageBox.warning(self, "Ordner konnte nicht geöffnet werden", str(exc))

    def _check_updates_automatically(self) -> None:
        self._begin_update_check(manual=False)

    def _check_for_updates(self) -> None:
        self._begin_update_check(manual=True)

    def _begin_update_check(self, manual: bool) -> None:
        manifest_url = UPDATE_MANIFEST_URL.strip()
        if not manifest_url:
            self.update_status_label.setText("Update-Quelle ist noch nicht eingerichtet.")
            if manual:
                QMessageBox.information(
                    self,
                    "Update-Suche nicht eingerichtet",
                    "Vor der Freigabe muss die permanente HTTPS-Adresse der Update-Datei "
                    "in tracker/update_config.py eingetragen werden.",
                )
            return
        if sys.platform != "win32":
            self.update_status_label.setText("Update-Prüfung ist nur in der Windows-App verfügbar.")
            if manual:
                QMessageBox.information(
                    self,
                    "Windows-App erforderlich",
                    "Updates können nur in der installierten Windows-x64-App installiert werden.",
                )
            return
        if self._update_check_thread is not None and self._update_check_thread.isRunning():
            if manual:
                self._announce("Die Update-Suche läuft bereits.")
            return

        self.update_check_button.setEnabled(False)
        self.update_status_label.setText("Suche nach Updates …")
        thread = UpdateCheckThread(
            manifest_url, APP_VERSION, UPDATE_CHANNEL, manual_check=manual, parent=self
        )
        self._update_check_thread = thread
        thread.finished.connect(self._on_update_check_thread_finished)
        thread.start()

    def _on_update_check_result(self, worker, release: ReleaseInfo | None, manual: bool) -> None:
        if self._update_check_thread is not worker:
            return
        if release is None:
            self.update_status_label.setText(f"Du verwendest die aktuelle Version v{APP_VERSION}.")
            if manual:
                QMessageBox.information(
                    self,
                    "Keine Updates verfügbar",
                    f"Whatnot Stream Tracker v{APP_VERSION} ist auf dem neuesten Stand.",
                )
            return

        self._update_release = release
        self.update_status_label.setText(f"Update v{release.version} ist verfügbar.")
        dismissed = self.config.setdefault("updates", {}).get("last_dismissed_version")
        if not manual and dismissed == release.version:
            return
        self._open_update_dialog(release)

    def _on_update_check_error(self, worker, message: str, manual: bool) -> None:
        if self._update_check_thread is not worker:
            return
        self.update_status_label.setText("Update-Server derzeit nicht erreichbar.")
        if manual:
            QMessageBox.warning(self, "Update-Suche fehlgeschlagen", message)

    def _on_update_check_thread_finished(self) -> None:
        worker = self.sender()
        if worker is not self._update_check_thread:
            return
        if worker.error_message:
            self._on_update_check_error(worker, worker.error_message, worker.manual_check)
        else:
            self._on_update_check_result(worker, worker.release, worker.manual_check)
        self._update_check_thread = None
        self.update_check_button.setEnabled(True)
        worker.deleteLater()

    def _open_update_dialog(self, release: ReleaseInfo) -> None:
        if self._update_dialog is not None and self._update_dialog.isVisible():
            return
        self._update_release = release
        dialog = UpdateDialog(release, APP_VERSION, self)
        self._update_dialog = dialog
        dialog.install_requested.connect(self._begin_update_download)
        dialog.cancel_download_requested.connect(self._cancel_update_download)
        dialog.finished.connect(
            lambda result, version=release.version:
                self._update_dialog_finished(version, result)
        )
        dialog.open()

    def _update_dialog_finished(self, version: str, result: int) -> None:
        if result == QDialog.DialogCode.Rejected:
            self.config.setdefault("updates", {})["last_dismissed_version"] = version
            self._save_config()
        self._update_dialog = None

    def _begin_update_download(self) -> None:
        release = self._update_release
        dialog = self._update_dialog
        if release is None or dialog is None:
            return
        if sys.platform != "win32" or not getattr(sys, "frozen", False):
            dialog.show_error("Das integrierte Update funktioniert nur in der installierten Windows-App.")
            return
        if self._worker is not None and self._worker.isRunning():
            dialog.show_error("Beende zuerst das laufende Tracking, bevor du aktualisierst.")
            return
        if self._update_download_thread is not None and self._update_download_thread.isRunning():
            return

        destination = Path(tempfile.gettempdir()) / (
            f"Whatnot-Stream-Tracker-v{release.version}-{uuid.uuid4().hex}-Setup.exe"
        )
        dialog.begin_download()
        thread = UpdateDownloadThread(release, destination, self)
        self._update_download_thread = thread
        thread.progress.connect(dialog.set_progress)
        thread.finished.connect(self._on_update_download_thread_finished)
        thread.start()

    def _cancel_update_download(self) -> None:
        thread = self._update_download_thread
        if thread is not None and thread.isRunning():
            thread.requestInterruption()
            if self._update_dialog is not None:
                self._update_dialog.begin_cancel()
        elif self._update_dialog is not None:
            self._update_dialog.finish_cancel()

    def _on_update_download_thread_finished(self) -> None:
        worker = self.sender()
        if worker is not self._update_download_thread:
            return
        self._update_download_thread = None
        worker.deleteLater()
        if worker.completed_path:
            self._start_verified_installer(Path(worker.completed_path))
        elif worker.was_cancelled:
            self.update_status_label.setText("Update-Download abgebrochen.")
            if self._update_dialog is not None:
                self._update_dialog.finish_cancel()
        else:
            message = worker.error_message or "Der Update-Download ist unerwartet fehlgeschlagen."
            self.update_status_label.setText("Update konnte nicht geladen werden.")
            if self._update_dialog is not None:
                self._update_dialog.show_error(message)

    def _start_verified_installer(self, setup_path: Path) -> None:
        if not setup_path.is_file():
            if self._update_dialog is not None:
                self._update_dialog.show_error("Die geprüfte Setup-Datei wurde nicht gefunden.")
            return
        app_path = Path(sys.executable).resolve()
        if not getattr(sys, "frozen", False) or app_path.name.lower() != "whatnotstreamtracker.exe":
            if self._update_dialog is not None:
                self._update_dialog.show_error("Der installierte Programmstarter konnte nicht gefunden werden.")
            return
        try:
            started = start_update_helper(setup_path, app_path)
        except Exception:
            started = False
        if not started:
            if self._update_dialog is not None:
                self._update_dialog.show_error(
                    "Der Update-Installer konnte nicht gestartet werden. "
                    f"Die geprüfte Setup-Datei bleibt erhalten: {setup_path}"
                )
            return

        self._update_installing = True
        self.update_status_label.setText("Update wird installiert. Das Programm startet danach neu.")
        if self._update_dialog is not None:
            self._update_dialog.finish_install_start()
        self.close()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def _animate_footer_opacity(self, target: float, clear_when_hidden: bool = False) -> None:
        effect = self._footer_opacity_effect
        if self._footer_animation is not None:
            self._footer_animation.stop()
            self._footer_animation.deleteLater()
            self._footer_animation = None
        if self._reduce_motion():
            effect.setOpacity(target)
            if clear_when_hidden:
                self.footer_message.clear()
            return
        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(PAGE_FADE_MS)
        animation.setStartValue(effect.opacity())
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        if clear_when_hidden:
            animation.finished.connect(self.footer_message.clear)
        self._footer_animation = animation
        animation.start()

    def _announce(self, message: str, kind: str = "info") -> None:
        if kind not in {"info", "ok", "warn", "err"}:
            kind = "info"
        self.footer_message.setText(message)
        self.footer_status.setAccessibleDescription(message)
        self._make_property_refresh(self.footer_dot, "state", kind)
        self._animate_footer_opacity(1.0)
        self._announcement_timer.start(ANNOUNCE_MS)

    def _hide_announcement(self) -> None:
        self._animate_footer_opacity(0.0, clear_when_hidden=True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "nav_indicator"):
            QTimer.singleShot(0, self._position_nav_indicator)
        if hasattr(self, "theme_indicator"):
            QTimer.singleShot(0, self._position_theme_indicator)

    def closeEvent(self, event):
        if not self._update_installing:
            download_thread = self._update_download_thread
            if download_thread is not None and download_thread.isRunning():
                answer = QMessageBox.question(
                    self,
                    "Update wird geladen",
                    "Der Update-Download läuft noch. Soll er abgebrochen und das Programm geschlossen werden?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                )
                if answer != QMessageBox.StandardButton.Yes:
                    event.ignore()
                    return
                download_thread.requestInterruption()
                if not download_thread.wait(15000):
                    QMessageBox.warning(
                        self,
                        "Update wird noch beendet",
                        "Der Download konnte noch nicht sicher beendet werden. Bitte erneut schließen.",
                    )
                    event.ignore()
                    return
            check_thread = self._update_check_thread
            if check_thread is not None and check_thread.isRunning():
                check_thread.requestInterruption()
                if not check_thread.wait(10000):
                    QMessageBox.warning(
                        self,
                        "Update-Prüfung läuft noch",
                        "Die Update-Prüfung ist noch nicht beendet. Bitte erneut schließen.",
                    )
                    event.ignore()
                    return
        worker = self._worker
        if worker is not None and worker.isRunning():
            answer = QMessageBox.question(
                self,
                "Tracking läuft",
                "Das Tracking läuft noch. Soll es beendet und das Programm geschlossen werden?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            worker.stop()
            if not worker.wait(18000):
                QMessageBox.warning(
                    self,
                    "Tracking wird noch beendet",
                    "Der aktuelle OCR-Schritt braucht noch Zeit. Bitte erneut schließen, "
                    "wenn der Status auf „Bereit“ gewechselt hat.",
                )
                event.ignore()
                return
        event.accept()


def create_application(argv=None) -> QApplication:
    app = QApplication(sys.argv if argv is None else argv)
    app.setApplicationName("Whatnot Stream Tracker")
    app.setOrganizationName("AX Cards")
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")
    return app


def main(argv=None) -> int:
    app = create_application(argv)
    window = MainWindow()
    window.show()
    return app.exec()
