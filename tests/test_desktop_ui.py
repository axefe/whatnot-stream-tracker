import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QFrame, QLabel

from tracker.app_paths import default_output_paths
from tracker.config import load_config
from tracker.gui.main_window import MainWindow, NAV_SLIDE_MS


class TestDesktopWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def create_window(self, directory: Path) -> MainWindow:
        config_path = directory / "config.json"
        config = load_config()
        config.setdefault("output", {}).update(
            default_output_paths(directory / "Documents", directory / "LocalData")
        )
        with patch(
            "tracker.gui.main_window.initialize_user_config",
            return_value=(config_path, config),
        ), patch(
            "tracker.gui.main_window.bundled_ocr_paths",
            return_value=(None, None),
        ):
            window = MainWindow()
        window.show()
        self.app.processEvents()
        return window

    def test_window_opens_with_tracking_preview_and_settings_pages(self):
        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                self.assertEqual(window.windowTitle(), "Whatnot Stream Tracker")
                self.assertEqual(window.stack.count(), 3)
                self.assertEqual([button.text() for button in window.nav_buttons], [
                    "Tracken", "Bildschirm", "Einstellungen"
                ])
                self.assertEqual(window.status_badge.text(), "Bereit")
                self.assertEqual(window._font_family, "Nunito")
                self.assertEqual(window.version_label.text(), "Whatnot Stream Tracker  ·  v1.4.4")
                self.assertEqual(window.theme_light_header_button.text(), "")
                self.assertEqual(window.theme_dark_header_button.text(), "")
                self.assertTrue(window.theme_dark_header_button.isChecked())
                self.assertEqual(window.status_badge_frame.property("state"), "ready")
                self.assertEqual(window.preview_label.property("empty"), "true")
                self.assertEqual(window.session_time_value.text(), "00:00:00")
                self.assertEqual(window.session_sales_value.text(), "0")
                self.assertEqual(window.session_time_value.font().featureValue(QFont.Tag.fromString("tnum")), 1)
                self.assertEqual(window.session_sales_value.font().featureValue(QFont.Tag.fromString("tnum")), 1)
                self.assertEqual(window.interval_spin.font().featureValue(QFont.Tag.fromString("tnum")), 1)
                self.assertIn("Bereich auswählen", window.start_button.text() + window.choose_area_button.text())
                self.assertFalse(window.config["capture"]["region"])
                self.assertEqual(window.update_check_button.text(), "Nach Updates suchen")
                self.assertIn("Updatesuche beim Programmstart aktiviert.", window.update_status_label.text())
            finally:
                window.close()
                self.app.processEvents()

    def test_navigation_tabs_fit_their_full_label_and_animate_to_actual_geometry(self):
        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                self.assertGreater(window.nav_bar.width(), 360)
                tab_widths = [button.width() for button in window.nav_buttons]
                self.assertEqual(len(set(tab_widths)), 1, "all three navigation tabs should stay balanced")
                for button in window.nav_buttons:
                    self.assertGreaterEqual(
                        button.width(), button.sizeHint().width(),
                        f"{button.text()!r} is clipped: width={button.width()}, required={button.sizeHint().width()}",
                    )

                for button in window.nav_buttons:
                    button.click()
                    self.app.processEvents()
                    self.assertTrue(button.isChecked())
                    self.assertGreaterEqual(button.width(), button.sizeHint().width(), button.text())
                    self.assertIsNotNone(window._nav_animation)
                    self.assertEqual(window._nav_animation.duration(), NAV_SLIDE_MS)
                    self.assertEqual(window._nav_animation.endValue(), button.geometry())
            finally:
                if window._nav_animation is not None:
                    window._nav_animation.stop()
                window.close()
                self.app.processEvents()

    def test_header_is_clean_centered_and_uses_icon_only_theme_buttons(self):
        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                header = window.nav_bar.parentWidget()
                for width in (900, 994, 1053, 1060, 1280):
                    window.resize(width, window.height())
                    self.app.processEvents()
                    self.assertAlmostEqual(
                        window.nav_bar.geometry().center().x(),
                        header.rect().center().x(),
                        delta=1,
                    )
                    self.assertGreaterEqual(
                        window.nav_bar.geometry().left(),
                        window.header_left_balance.geometry().right() + 16,
                    )
                    self.assertLessEqual(
                        window.nav_bar.geometry().right() + 16,
                        window.header_theme_control.x(),
                    )
                    # No navigation tab/focus ring may spill past the pill's
                    # 4 px inner layout margin or become clipped at its edge.
                    button_area_height = window.nav_bar.height() - 10  # border + 4 px margins
                    for button in window.nav_buttons:
                        # Qt's stylesheet dimensions exclude the 1 px button borders,
                        # so the rendered widget may be 2 px taller than max-height.
                        self.assertLessEqual(button.height(), button_area_height)
                        self.assertGreaterEqual(button.geometry().top(), 4)
                        self.assertLessEqual(
                            button.geometry().bottom(), window.nav_bar.height() - 5
                        )
                    self.assertLessEqual(
                        window.header_theme_control.x() + window.header_theme_control.width(),
                        header.width() - 22,
                    )
                self.assertEqual(window.header_theme_control.width(), 104)
                self.assertEqual(window.header_theme_control.height(), 48)
                for object_name in ("brandMark", "brandName", "brandSub", "themeIconTile", "themeTextLabel"):
                    self.assertIsNone(window.findChild(QLabel, object_name), object_name)
                theme_buttons = (
                    window.theme_light_header_button,
                    window.theme_dark_header_button,
                    window.theme_light_button,
                    window.theme_dark_button,
                )
                for button in theme_buttons:
                    self.assertEqual(button.text(), "")
                    self.assertFalse(button.icon().isNull())
                self.assertEqual(window.theme_light_header_button.accessibleName(), "Hellmodus")
                self.assertEqual(window.theme_dark_header_button.accessibleName(), "Dunkelmodus")
                self.assertEqual(window.theme_light_button.accessibleName(), "Hellmodus")
                self.assertEqual(window.theme_dark_button.accessibleName(), "Dunkelmodus")
                self.assertEqual(window.theme_light_header_button.toolTip(), "Hellmodus")
                self.assertEqual(window.theme_dark_header_button.toolTip(), "Dunkelmodus")
                self.assertEqual(window.theme_light_button.toolTip(), "Hellmodus")
                self.assertEqual(window.theme_dark_button.toolTip(), "Dunkelmodus")
            finally:
                window.close()
                self.app.processEvents()

    def test_window_fits_screen_and_settings_theme_icons_are_unclipped(self):
        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                screen = self.app.primaryScreen()
                if screen is not None:
                    available = screen.availableGeometry()
                    if available.width() > 100 and available.height() > 100:
                        self.assertLessEqual(window.width() + 48, available.width())
                        self.assertLessEqual(window.height() + 48, available.height())

                available_width = screen.availableGeometry().width() if screen is not None else 994
                test_width = max(window.minimumWidth(), min(994, available_width - 48))
                window.resize(test_width, window.height())
                window.nav_buttons[2].click()
                self.app.processEvents()

                scroll = window.settings_scroll
                contents = scroll.widget()
                theme_control = contents.findChild(QFrame, "themeSegment")
                self.assertIsNotNone(theme_control)
                self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
                control_pos = theme_control.mapTo(contents, QPoint(0, 0))
                self.assertGreaterEqual(control_pos.x(), 0)
                self.assertLessEqual(control_pos.x() + theme_control.width(), contents.width())
                self.assertEqual(theme_control.width(), 104)
                self.assertEqual(theme_control.height(), 48)
                for button in (window.theme_light_button, window.theme_dark_button):
                    self.assertEqual(button.width(), 40)
                    self.assertEqual(button.height(), 40)
            finally:
                window.close()
                self.app.processEvents()

    def test_navigation_theme_and_motion_setting_are_persisted(self):
        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                window.nav_buttons[1].click()
                self.app.processEvents()
                self.assertEqual(window.stack.currentIndex(), 1)

                window.nav_buttons[2].click()
                self.app.processEvents()
                self.assertEqual(window.stack.currentIndex(), 2)

                window.theme_light_button.click()
                self.app.processEvents()
                self.assertEqual(window.theme_name, "light")
                self.assertTrue(window.theme_light_button.isChecked())
                self.assertTrue(window.theme_light_header_button.isChecked())
                self.assertFalse(window.theme_dark_header_button.isChecked())
                self.assertIn("#8a6500", window.styleSheet())
                self.assertEqual(window.config["ui"]["theme"], "light")

                window.theme_dark_header_button.click()
                self.app.processEvents()
                self.assertEqual(window.theme_name, "dark")
                self.assertTrue(window.theme_dark_button.isChecked())
                self.assertTrue(window.theme_dark_header_button.isChecked())

                window.theme_light_button.click()
                self.app.processEvents()
                self.assertEqual(window.theme_name, "light")
                self.assertTrue(window.theme_light_header_button.isChecked())
                self.assertEqual(window.config["ui"]["theme"], "light")

                window.reduce_motion_checkbox.setChecked(True)
                self.app.processEvents()
                self.assertTrue(window.config["ui"]["reduce_motion"])
                saved = load_config(window.config_path)
                self.assertEqual(saved["ui"]["theme"], "light")
                self.assertTrue(saved["ui"]["reduce_motion"])
            finally:
                window.close()
                self.app.processEvents()

    def test_v3_sale_card_and_live_state_render_without_touching_writer(self):
        from tracker.state import SaleRecord

        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                record = SaleRecord("2026-12-14T12:00:00+00:00", "Test Spot", 42.5, "42,50 €", "hoch", "OK")
                window._on_sale_saved(record)
                self.app.processEvents()
                self.assertEqual(window.last_sale_label.text(), "Test Spot")
                self.assertEqual(window.sale_price_label.text(), "42,50 €")
                self.assertEqual(window.sale_confidence_label.text(), "Sicherheit: Hoch")
                self.assertEqual(window.session_sales_value.text(), "1")
                self.assertTrue(window.sale_data_widget.isVisible())
                self.assertEqual(window.last_sale_panel.property("flash"), "on")
                self.assertEqual(window.footer_dot.property("state"), "ok")

                window.config["capture"]["region"] = [0, 0, 500, 300]
                window._active_page = 1
                window._tracking_state = "ready"
                window._last_preview = None
                with patch.object(window, "_capture_idle_preview"):
                    window._update_preview_mode()
                self.assertEqual(window.live_badge.property("state"), "idle")

                window._last_preview = object()
                window._tracking_state = "running"
                window._update_preview_mode()
                self.assertEqual(window.preview_live_label.text(), "Live-Vorschau")
                self.assertEqual(window.live_badge.property("state"), "live")
            finally:
                window.close()
                self.app.processEvents()

    def test_theme_stylesheet_has_no_broken_replacement_tokens(self):
        with tempfile.TemporaryDirectory() as temp:
            window = self.create_window(Path(temp))
            try:
                style = window.styleSheet()
                for invalid_token in ("$surface", "$accent", "#191e24_alt", "#f2bf26_text"):
                    self.assertNotIn(invalid_token, style)
                self.assertIn("#1c2129", style)
                self.assertIn("#f2bf26", style)
            finally:
                window.close()
                self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
