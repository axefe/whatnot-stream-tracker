"""Background screen capture/OCR loop used by the desktop UI."""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QImage

from tracker.app_paths import bundled_ocr_paths
from tracker.capture import ScreenCapture
from tracker.ocr import ocr_text
from tracker.state import AuctionTracker
from tracker.writer import ResultWriter


def pil_to_qimage(image: Image.Image, max_size: tuple[int, int] | None = None) -> QImage:
    """Make an owned Qt image so it remains valid after the PIL buffer is freed."""
    image = image.convert("RGB")
    if max_size:
        image.thumbnail(max_size, Image.Resampling.LANCZOS)
    width, height = image.size
    raw = image.tobytes("raw", "RGB")
    return QImage(raw, width, height, width * 3, QImage.Format.Format_RGB888).copy()


class TrackerWorker(QThread):
    preview_ready = Signal(QImage)
    text_read = Signal(str)
    sale_saved = Signal(object)
    error_occurred = Signal(str)

    def __init__(self, config: dict, parent=None):
        super().__init__(parent)
        self.config = config
        self._condition = threading.Condition()
        self._paused = False
        self._stopping = False
        self._pause_generation = 0
        self.setObjectName("WhatnotTrackerWorker")

    def pause(self) -> None:
        with self._condition:
            if not self._paused:
                self._paused = True
                self._pause_generation += 1
            self._condition.notify_all()

    def resume(self) -> None:
        with self._condition:
            self._paused = False
            self._condition.notify_all()

    def stop(self) -> None:
        with self._condition:
            self._stopping = True
            self._condition.notify_all()

    def _wait_until_active(self) -> bool:
        with self._condition:
            while self._paused and not self._stopping:
                self._condition.wait()
            return not self._stopping

    def _pause_token(self) -> int:
        with self._condition:
            return self._pause_generation

    def _frame_was_interrupted(self, pause_token: int) -> bool:
        with self._condition:
            return self._paused or self._pause_generation != pause_token

    def _wait_for_interval(self, seconds: float) -> bool:
        deadline = time.monotonic() + max(0.0, seconds)
        with self._condition:
            while not self._stopping:
                while self._paused and not self._stopping:
                    self._condition.wait()
                if self._stopping:
                    return False
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return True
                self._condition.wait(timeout=min(remaining, 0.2))
        return False

    def _logger(self) -> logging.Logger:
        logger = logging.getLogger("whatnot_tracker.desktop")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()

        log_value = self.config.get("output", {}).get("log_path")
        if log_value:
            path = Path(log_value).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(path, encoding="utf-8")
            handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
            handler.name = "whatnot-run-handler"
            logger.addHandler(handler)
        return logger

    def _ocr_runtime(self) -> tuple[str | None, str | None]:
        ocr_config = self.config.setdefault("ocr", {})
        configured_executable = ocr_config.get("tesseract_cmd")
        configured_data = ocr_config.get("tessdata_dir")

        bundled_executable, bundled_data = bundled_ocr_paths()
        if bundled_executable:
            configured_executable = bundled_executable
        if bundled_data:
            configured_data = bundled_data

        if configured_executable and not Path(configured_executable).is_file():
            configured_executable = None
        if configured_executable is None:
            raise FileNotFoundError(
                "Tesseract OCR wurde nicht gefunden. Bitte die installierte Version "
                "reparieren oder das vollständige Setup erneut installieren."
            )

        if configured_data:
            missing = [
                language for language in ("deu", "eng")
                if not (Path(configured_data) / f"{language}.traineddata").is_file()
            ]
            if missing:
                raise FileNotFoundError(
                    "OCR-Sprachdateien fehlen: " + ", ".join(missing) + ". "
                    "Bitte das Setup reparieren oder die OCR-Sprachdaten erneut installieren."
                )

        ocr_config["tesseract_cmd"] = configured_executable
        if configured_data:
            ocr_config["tessdata_dir"] = configured_data
        return configured_executable, configured_data

    def run(self) -> None:
        capture = None
        writer = None
        logger = logging.getLogger("whatnot_tracker.desktop")
        try:
            logger = self._logger()
            region = self.config.get("capture", {}).get("region")
            if not region or len(region) != 4:
                raise ValueError("Bitte zuerst einen gültigen Bildschirmbereich auswählen.")

            tesseract_cmd, tessdata_dir = self._ocr_runtime()
            capture_config = self.config["capture"]
            ocr_config = self.config["ocr"]
            detection_config = self.config["detection"]
            output_config = self.config["output"]

            capture = ScreenCapture(
                region=region,
                monitor=capture_config.get("monitor", 1),
            )
            writer = ResultWriter(
                output_config["csv_path"],
                output_config["xlsx_path"],
            )
            session_path = writer.start_session()
            logger.info("Excel-Sitzung gestartet: %s", session_path)
            tracker = AuctionTracker(
                sold_keywords=detection_config["sold_keywords"],
                sold_confirm_frames=detection_config["sold_confirm_frames"],
                reset_after_frames=detection_config["reset_after_frames"],
                min_title_length=detection_config["min_title_length"],
            )

            interval = max(0.25, float(capture_config.get("interval_seconds", 1.0)))
            debug_enabled = bool(capture_config.get("save_debug_frames", False))
            debug_dir = Path(capture_config.get("debug_dir", "debug_frames"))
            if debug_enabled:
                debug_dir.mkdir(parents=True, exist_ok=True)

            logger.info("Tracking gestartet; Intervall %.2f Sekunden.", interval)
            frame_number = 0
            while self._wait_until_active():
                pause_token = self._pause_token()
                started_at = time.monotonic()
                frame = capture.grab()
                self.preview_ready.emit(pil_to_qimage(frame, (960, 540)))

                # Bound one OCR call so Stop/close cannot wait indefinitely.
                text = ocr_text(
                    frame,
                    lang=ocr_config.get("lang", "deu+eng"),
                    psm=ocr_config.get("psm", 11),
                    upscale=ocr_config.get("upscale", 2),
                    tesseract_cmd=tesseract_cmd,
                    tessdata_dir=tessdata_dir,
                    timeout=15,
                )

                # If the user paused during OCR, discard that old frame instead
                # of unexpectedly recording it after the pause.
                if self._frame_was_interrupted(pause_token):
                    continue

                self.text_read.emit(text or "")
                if debug_enabled:
                    frame.save(debug_dir / f"frame_{frame_number:05d}.png")

                record = tracker.process(text)
                if record is not None:
                    writer.write(record)
                    logger.info("Verkauf gespeichert: %s | %s", record.spot, record.price)
                    self.sale_saved.emit(record)

                frame_number += 1
                elapsed = time.monotonic() - started_at
                if not self._wait_for_interval(interval - elapsed):
                    break
            logger.info("Tracking beendet.")
        except Exception as exc:  # failures are reported in the UI and log
            try:
                logger.exception("Trackingfehler")
            except Exception:
                pass
            self.error_occurred.emit(f"{type(exc).__name__}: {exc}")
        finally:
            if writer is not None:
                try:
                    writer.end_session()
                except Exception:
                    logger.exception("Excel-Sitzung konnte nicht sauber beendet werden.")
            if capture is not None:
                capture.close()
            for handler in list(logger.handlers):
                if handler.name == "whatnot-run-handler":
                    logger.removeHandler(handler)
                    handler.close()
