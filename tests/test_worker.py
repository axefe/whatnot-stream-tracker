import csv
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PIL import Image
from openpyxl import load_workbook
from PySide6.QtWidgets import QApplication

from tracker.config import DEFAULT_CONFIG
from tracker.gui.worker import TrackerWorker


class FakeScreenCapture:
    def __init__(self, *args, **kwargs):
        self.closed = False

    def grab(self):
        return Image.new("RGB", (320, 180), "black")

    def close(self):
        self.closed = True


class TestTrackerWorkerIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    @staticmethod
    def _sale_text(title, price):
        return f"{title}\nVerkauft {price} €\nusername hat gewonnen"

    @staticmethod
    def _csv_rows(path):
        if not path.is_file():
            return []
        with path.open("r", encoding="utf-8-sig", newline="") as csv_file:
            return list(csv.reader(csv_file))

    def _run_session(self, config, csv_path, expected_csv_rows, recognized_texts):
        worker = TrackerWorker(config)
        errors = []
        worker.error_occurred.connect(errors.append)
        text_iter = iter(recognized_texts)

        def fake_ocr(*args, **kwargs):
            return next(text_iter, "")

        with patch("tracker.gui.worker.ScreenCapture", FakeScreenCapture), patch(
            "tracker.gui.worker.ocr_text", side_effect=fake_ocr
        ), patch("tracker.gui.worker.bundled_ocr_paths", return_value=(None, None)):
            worker.start()
            deadline = time.monotonic() + 8.0
            while time.monotonic() < deadline:
                self.app.processEvents()
                if len(self._csv_rows(csv_path)) >= expected_csv_rows or errors:
                    break
                time.sleep(0.025)
            worker.stop()
            self.assertTrue(worker.wait(5000), "Tracker-Thread wurde nicht beendet.")

        self.app.processEvents()
        return errors

    def test_each_worker_session_appends_multiple_sales_to_its_own_xlsx(self):
        first_title = "RTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19"
        second_title = "RTB #3 Topps Chrome Hobby Box Bundesliga 2026"

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            fake_tesseract = root / "tesseract.exe"
            fake_tesseract.write_bytes(b"mock executable path for patched OCR")
            csv_path = root / "Documents" / "ergebnisse.csv"
            xlsx_path = root / "Documents" / "Ergebnisse" / "ergebnisse.xlsx"
            log_path = root / "LocalData" / "tracker.log"

            config = {
                key: (value.copy() if isinstance(value, dict) else value)
                for key, value in DEFAULT_CONFIG.items()
            }
            config["capture"] = {
                **DEFAULT_CONFIG["capture"],
                "region": [0, 0, 320, 180],
                "interval_seconds": 0.25,
            }
            config["ocr"] = {**DEFAULT_CONFIG["ocr"], "tesseract_cmd": str(fake_tesseract)}
            config["output"] = {
                "csv_path": str(csv_path),
                "xlsx_path": str(xlsx_path),
                "log_path": str(log_path),
            }

            first_session_texts = [
                self._sale_text(first_title, "30"),
                self._sale_text(first_title, "30"),
                "",
                "",
                "",
                self._sale_text(second_title, "42,50"),
                self._sale_text(second_title, "42,50"),
            ]
            errors = self._run_session(config, csv_path, 3, first_session_texts)
            self.assertEqual(errors, [])

            third_title = "RTB #4 UEFA Club Competition Box"
            fourth_title = "RTB #5 Match Attax Mega Tin"
            second_session_texts = [
                self._sale_text(third_title, "18"),
                self._sale_text(third_title, "18"),
                "",
                "",
                "",
                self._sale_text(fourth_title, "24"),
                self._sale_text(fourth_title, "24"),
            ]
            errors = self._run_session(config, csv_path, 5, second_session_texts)
            self.assertEqual(errors, [])

            self.assertTrue(log_path.is_file())
            rows = self._csv_rows(csv_path)
            self.assertEqual(len(rows), 5)  # header + two sessions x two sales

            workbooks = sorted(xlsx_path.parent.glob("*.xlsx"))
            self.assertEqual(len(workbooks), 2)
            self.assertTrue(workbooks[0].name.endswith(" - 001.xlsx"))
            self.assertTrue(workbooks[1].name.endswith(" - 002.xlsx"))

            first_book = load_workbook(workbooks[0], data_only=True)
            first_sheet = first_book.active
            self.assertEqual(first_sheet.title, "Verkäufe")
            self.assertEqual(first_sheet.max_row, 3)
            self.assertEqual([first_sheet["A2"].value, first_sheet["A3"].value], [first_title, second_title])
            first_book.close()

            second_book = load_workbook(workbooks[1], data_only=True)
            second_sheet = second_book.active
            self.assertEqual(second_sheet.max_row, 3)
            self.assertEqual([second_sheet["A2"].value, second_sheet["A3"].value], [third_title, fourth_title])
            second_book.close()


if __name__ == "__main__":
    unittest.main()
