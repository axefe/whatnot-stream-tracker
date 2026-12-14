"""Display-free behavior tests for the update dialog."""
from __future__ import annotations

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog

from tracker.gui.update_dialog import UpdateDialog
from tracker.update_service import ReleaseInfo


class TestUpdateDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def make_dialog(self):
        release = ReleaseInfo(
            version="1.4.1",
            setup_url="https://updates.example.test/Whatnot-Stream-Tracker-v1.4.1-Setup.exe",
            sha256="a" * 64,
            release_notes="Schnellere Update-Prüfung",
        )
        return UpdateDialog(release, "1.4.0")

    def test_update_prompt_shows_release_and_explicit_install_button(self):
        dialog = self.make_dialog()
        try:
            self.assertIn("1.4.1", dialog.title_label.text())
            self.assertIn("1.4.0", dialog.version_label.text())
            self.assertEqual(dialog.install_button.text(), "Jetzt aktualisieren")
            self.assertEqual(dialog.notes_edit.toPlainText(), "Schnellere Update-Prüfung")
        finally:
            dialog.close()

    def test_download_progress_and_error_restore_retry_controls(self):
        dialog = self.make_dialog()
        try:
            dialog.begin_download()
            self.assertFalse(dialog.progress_bar.isHidden())
            self.assertFalse(dialog.install_button.isEnabled())
            dialog.set_progress(42)
            self.assertEqual(dialog.progress_bar.value(), 42)
            dialog.show_error("Download fehlgeschlagen")
            self.assertTrue(dialog.progress_bar.isHidden())
            self.assertTrue(dialog.install_button.isEnabled())
            self.assertEqual(dialog.install_button.text(), "Erneut versuchen")
        finally:
            dialog.close()

    def test_cancel_during_download_emits_cancel_signal(self):
        dialog = self.make_dialog()
        events = []
        dialog.cancel_download_requested.connect(lambda: events.append("cancel"))
        try:
            dialog.begin_download()
            dialog.cancel_button.click()
            self.assertEqual(events, ["cancel"])
            self.assertEqual(dialog.status_label.text(), "Der Download wird abgebrochen …")
        finally:
            dialog._download_active = False
            dialog.close()

    def test_escape_reject_while_downloading_requests_cancel_without_closing(self):
        dialog = self.make_dialog()
        events = []
        dialog.cancel_download_requested.connect(lambda: events.append("cancel"))
        dialog.begin_download()
        dialog.reject()
        self.assertEqual(events, ["cancel"])
        self.assertTrue(dialog._download_active)
        dialog._download_active = False
        dialog.close()

    def test_install_finish_accepts_instead_of_dismissing(self):
        dialog = self.make_dialog()
        dialog.begin_download()
        dialog.finish_install_start()
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)


if __name__ == "__main__":
    unittest.main()
