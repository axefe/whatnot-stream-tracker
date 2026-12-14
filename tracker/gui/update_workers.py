"""Background workers for update checks and installer downloads."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Signal

from tracker.update_service import (
    ReleaseInfo,
    UpdateCancelled,
    UpdateError,
    download_setup,
    fetch_latest_release,
)


class UpdateCheckThread(QThread):
    def __init__(
        self,
        manifest_url: str,
        current_version: str,
        channel: str,
        manual_check: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.manifest_url = manifest_url
        self.current_version = current_version
        self.channel = channel
        self.manual_check = manual_check
        self.release: ReleaseInfo | None = None
        self.error_message: str | None = None

    def run(self) -> None:
        try:
            self.release = fetch_latest_release(
                self.manifest_url,
                self.current_version,
                expected_channel=self.channel,
            )
        except UpdateError as exc:
            self.error_message = str(exc)
        except Exception:
            self.error_message = "Die Update-Suche ist unerwartet fehlgeschlagen."


class UpdateDownloadThread(QThread):
    progress = Signal(int)

    def __init__(self, release: ReleaseInfo, destination: str | Path, parent=None):
        super().__init__(parent)
        self.release = release
        self.destination = Path(destination)
        self.completed_path: str | None = None
        self.error_message: str | None = None
        self.was_cancelled = False

    def run(self) -> None:
        try:
            path = download_setup(
                self.release,
                self.destination,
                progress_callback=self.progress.emit,
                cancel_requested=self.isInterruptionRequested,
            )
        except UpdateCancelled:
            self.was_cancelled = True
        except UpdateError as exc:
            self.error_message = str(exc)
        except Exception:
            self.error_message = "Der Update-Download ist unerwartet fehlgeschlagen."
        else:
            self.completed_path = str(path)
