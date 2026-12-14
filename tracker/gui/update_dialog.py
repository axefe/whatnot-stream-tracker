"""Theme-inheriting dialog shown when a newer tracker release is available."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout

from tracker.update_service import ReleaseInfo


class UpdateDialog(QDialog):
    install_requested = Signal()
    cancel_download_requested = Signal()

    def __init__(self, release: ReleaseInfo, current_version: str, parent=None):
        super().__init__(parent)
        self.release = release
        self._download_active = False
        self.setObjectName("updateDialog")
        self.setWindowTitle("Update verfügbar")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(12)

        self.title_label = QLabel(f"Version {release.version} ist verfügbar")
        self.title_label.setObjectName("updateTitle")
        layout.addWidget(self.title_label)

        self.version_label = QLabel(f"Installiert: {current_version}")
        self.version_label.setObjectName("updateStatusLabel")
        layout.addWidget(self.version_label)

        notes_heading = QLabel("Änderungen in dieser Version")
        notes_heading.setObjectName("updateNotesHeading")
        layout.addWidget(notes_heading)

        self.notes_edit = QPlainTextEdit()
        self.notes_edit.setObjectName("updateNotes")
        self.notes_edit.setReadOnly(True)
        self.notes_edit.setPlainText(release.release_notes.strip() or "Verbesserungen und Fehlerbehebungen für den Whatnot Stream Tracker.")
        self.notes_edit.setMaximumHeight(150)
        layout.addWidget(self.notes_edit)

        self.status_label = QLabel("Das Setup wird vor dem Start per SHA-256 geprüft.")
        self.status_label.setObjectName("updateStatusLabel")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.progress_bar = QProgressBar()
        self.progress_bar.setObjectName("updateProgressBar")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.hide()
        layout.addWidget(self.progress_bar)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.cancel_button = QPushButton("Später")
        self.cancel_button.setObjectName("secondaryButton")
        self.cancel_button.clicked.connect(self._cancel_or_close)
        buttons.addWidget(self.cancel_button)
        self.install_button = QPushButton("Jetzt aktualisieren")
        self.install_button.setObjectName("primaryButton")
        self.install_button.setDefault(True)
        self.install_button.clicked.connect(self.install_requested.emit)
        buttons.addWidget(self.install_button)
        layout.addLayout(buttons)

    def begin_download(self) -> None:
        self._download_active = True
        self.status_label.setText("Update wird über HTTPS geladen …")
        self.progress_bar.setRange(0, 0)
        self.progress_bar.show()
        self.install_button.setEnabled(False)
        self.install_button.setText("Wird geladen …")
        self.cancel_button.setText("Abbrechen")
        self.cancel_button.setEnabled(True)

    def set_progress(self, percent: int) -> None:
        if percent < 0:
            self.progress_bar.setRange(0, 0)
            self.status_label.setText("Update wird geladen …")
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(max(0, min(100, percent)))
            self.status_label.setText(f"Update wird geladen … {self.progress_bar.value()} %")

    def begin_cancel(self) -> None:
        self.status_label.setText("Der Download wird abgebrochen …")
        self.cancel_button.setEnabled(False)
        self.install_button.setEnabled(False)

    def finish_cancel(self) -> None:
        self._download_active = False
        super().reject()

    def finish_install_start(self) -> None:
        self._download_active = False
        super().accept()

    def show_error(self, message: str) -> None:
        self._download_active = False
        self.progress_bar.hide()
        self.status_label.setText(message)
        self.install_button.setEnabled(True)
        self.install_button.setText("Erneut versuchen")
        self.cancel_button.setEnabled(True)
        self.cancel_button.setText("Später")

    def _cancel_or_close(self) -> None:
        if self._download_active:
            self.begin_cancel()
            self.cancel_download_requested.emit()
        else:
            self.reject()

    def reject(self) -> None:
        """Treat Escape like Cancel while downloading; never orphan a worker."""
        if self._download_active:
            self.begin_cancel()
            self.cancel_download_requested.emit()
            return
        super().reject()

    def closeEvent(self, event) -> None:
        if self._download_active:
            self.begin_cancel()
            self.cancel_download_requested.emit()
            event.ignore()
            return
        event.accept()
