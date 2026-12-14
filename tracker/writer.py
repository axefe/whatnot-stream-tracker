"""Schreibt Verkaufsergebnisse fortlaufend als CSV und je Tracking-Sitzung als XLSX."""
import csv
import logging
import os
import tempfile
from datetime import datetime

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font

# Eine XLSX-Datei entspricht einer Sitzung; jeder erkannte Verkauf ist eine Zeile.
HEADERS = ["Spot", "Preis", "Sicherheit"]
# CSV bleibt als fortlaufender, ausführlicher Export über alle Sitzungen erhalten.
CSV_HEADERS = ["Zeitstempel", "Spot", "Endpreis", "Preis_Roh", "Konfidenz", "Notizen"]
GERMAN_MONTHS = (
    "Januar", "Februar", "März", "April", "Mai", "Juni",
    "Juli", "August", "September", "Oktober", "November", "Dezember",
)


def _price_str(price):
    if price is None:
        return ""
    return f"{price:.2f}"


def _csv_row(record):
    return [
        record.timestamp,
        record.spot,
        _price_str(record.price),
        record.price_raw,
        record.confidence,
        record.notes,
    ]


def _xlsx_row(record):
    return [
        record.spot,
        round(record.price, 2) if record.price is not None else "",
        record.confidence,
    ]


def _as_datetime(value):
    if isinstance(value, datetime):
        return value
    timestamp = str(value)
    if timestamp.endswith("Z"):
        timestamp = timestamp[:-1] + "+00:00"
    return datetime.fromisoformat(timestamp)


def _date_stem(timestamp):
    """Return the German date portion, e.g. '09 Dezember 2026'."""
    recorded_at = _as_datetime(timestamp)
    return f"{recorded_at.day:02d} {GERMAN_MONTHS[recorded_at.month - 1]} {recorded_at.year}"


class ResultWriter:
    def __init__(self, csv_path, xlsx_path):
        self.csv_path = csv_path
        # xlsx_path determines the output directory. A bare legacy filename is
        # routed into ./Ergebnisse instead of leaving spreadsheets in the root.
        self.xlsx_path = xlsx_path
        self._session_xlsx_path = None
        self._ensure_csv_headers()

    @property
    def session_xlsx_path(self):
        """The active session workbook, or None when no session is open."""
        return self._session_xlsx_path

    def _ensure_csv_headers(self):
        csv_dir = os.path.dirname(os.path.abspath(self.csv_path))
        os.makedirs(csv_dir, exist_ok=True)
        if not os.path.exists(self.csv_path):
            with open(self.csv_path, "w", newline="", encoding="utf-8-sig") as f:
                csv.writer(f).writerow(CSV_HEADERS)

    def _xlsx_output_dir(self):
        configured_path = os.fspath(self.xlsx_path or "")
        if not os.path.dirname(os.path.normpath(configured_path)):
            return os.path.abspath("Ergebnisse")
        return os.path.dirname(os.path.abspath(configured_path))

    def _reserve_session_path(self, started_at):
        """Reserve a unique daily workbook name without overwriting existing files."""
        output_dir = self._xlsx_output_dir()
        os.makedirs(output_dir, exist_ok=True)
        stem = _date_stem(started_at)

        # Continue after existing numbered files. A legacy unsuffixed daily file
        # counts as entry 001, but is never opened or modified.
        highest = 1 if os.path.exists(os.path.join(output_dir, f"{stem}.xlsx")) else 0
        prefix = f"{stem} - "
        prefix_lower = prefix.lower()
        for filename in os.listdir(output_dir):
            lowered = filename.lower()
            if lowered.startswith(prefix_lower) and lowered.endswith(".xlsx"):
                serial = filename[len(prefix):-5]
                if serial.isdigit():
                    highest = max(highest, int(serial))

        number = highest + 1
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0)
        while True:
            path = os.path.join(output_dir, f"{stem} - {number:03d}.xlsx")
            try:
                descriptor = os.open(path, flags, 0o666)
            except FileExistsError:
                number += 1
                continue
            os.close(descriptor)
            return path

    @staticmethod
    def _save_workbook_atomic(workbook, path):
        """Write a complete workbook beside the target, then replace it atomically."""
        output_dir = os.path.dirname(os.path.abspath(path))
        descriptor, temporary_path = tempfile.mkstemp(
            prefix=".whatnot-session-",
            suffix=".tmp.xlsx",
            dir=output_dir,
        )
        os.close(descriptor)
        try:
            workbook.save(temporary_path)
            os.replace(temporary_path, path)
        finally:
            if os.path.exists(temporary_path):
                os.remove(temporary_path)

    def _create_session_workbook(self, path):
        workbook = Workbook()
        try:
            sheet = workbook.active
            sheet.title = "Verkäufe"
            sheet.append(HEADERS)
            for cell in sheet[1]:
                cell.font = Font(bold=True)
            sheet.freeze_panes = "A2"
            sheet.column_dimensions["A"].width = 48
            sheet.column_dimensions["B"].width = 16
            sheet.column_dimensions["C"].width = 18
            sheet.auto_filter.ref = "A1:C1"
            self._save_workbook_atomic(workbook, path)
        finally:
            workbook.close()

    def start_session(self, started_at=None):
        """Create and reserve one workbook for a new Start-to-Stop session."""
        if self._session_xlsx_path is not None:
            raise RuntimeError("Eine Tracking-Sitzung ist bereits geöffnet.")

        session_started_at = started_at or datetime.now().astimezone()
        xlsx_path = self._reserve_session_path(session_started_at)
        try:
            self._create_session_workbook(xlsx_path)
        except Exception:
            if os.path.exists(xlsx_path):
                os.remove(xlsx_path)
            raise

        self._session_xlsx_path = xlsx_path
        logging.getLogger("tracker").info("Excel-Sitzung gestartet: %s", xlsx_path)
        return xlsx_path

    def end_session(self):
        """Close the active session; its workbook is already saved after each sale."""
        xlsx_path = self._session_xlsx_path
        if xlsx_path is not None:
            logging.getLogger("tracker").info("Excel-Sitzung beendet: %s", xlsx_path)
        self._session_xlsx_path = None
        return xlsx_path

    def _append_sale_to_session(self, record):
        workbook = load_workbook(self._session_xlsx_path)
        try:
            sheet = workbook.active
            sheet.append(_xlsx_row(record))
            row_number = sheet.max_row
            sheet[f"B{row_number}"].number_format = '0.00 "€"'
            sheet.auto_filter.ref = f"A1:C{row_number}"
            self._save_workbook_atomic(workbook, self._session_xlsx_path)
        finally:
            workbook.close()

    def write(self, record):
        # Keep direct/legacy callers safe: the first result lazily opens a session.
        # The desktop and CLI explicitly start one at tracking start instead.
        if self._session_xlsx_path is None:
            self.start_session(record.timestamp)

        self._append_sale_to_session(record)
        with open(self.csv_path, "a", newline="", encoding="utf-8-sig") as f:
            csv.writer(f).writerow(_csv_row(record))

        logging.getLogger("tracker").info(
            "Verkauf zur Sitzungs-Excel hinzugefügt: Spot=%r Preis=%r Sicherheit=%s Datei=%s",
            record.spot,
            record.price,
            record.confidence,
            self._session_xlsx_path,
        )
