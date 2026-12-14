import csv
import os
import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook, load_workbook

from tracker.state import SaleRecord
from tracker.writer import CSV_HEADERS, HEADERS, ResultWriter


class TestWriter(unittest.TestCase):
    @staticmethod
    def record(timestamp="2026-11-17T20:00:00+01:00", spot="RTB #2", price=30.0):
        return SaleRecord(timestamp, spot, price, f"{price:g} €", "hoch", "OK")

    @staticmethod
    def read_workbook(path):
        workbook = load_workbook(path, data_only=True)
        return workbook

    def test_one_xlsx_per_session_contains_all_sales_and_csv_stays_cumulative(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = os.path.join(temp_dir, "ergebnisse.csv")
            xlsx_dir = os.path.join(temp_dir, "Ergebnisse")
            writer = ResultWriter(csv_path, os.path.join(xlsx_dir, "ergebnisse.xlsx"))
            self.assertFalse(os.path.exists(xlsx_dir))

            session_path = writer.start_session("2026-11-17T19:55:00+01:00")
            self.assertEqual(os.path.basename(session_path), "17 November 2026 - 001.xlsx")
            self.assertTrue(os.path.isfile(session_path))  # created on Start, even before first sale

            workbook = self.read_workbook(session_path)
            sheet = workbook.active
            self.assertEqual(sheet.title, "Verkäufe")
            self.assertEqual([sheet.cell(1, col).value for col in range(1, 4)], HEADERS)
            self.assertEqual(sheet.max_row, 1)  # header; session has not recorded a sale yet
            workbook.close()

            writer.write(self.record())
            writer.write(self.record(spot="RTB #3", price=42.5))
            writer.end_session()

            with open(csv_path, encoding="utf-8-sig", newline="") as csv_file:
                rows = list(csv.reader(csv_file))
            self.assertEqual(rows[0], CSV_HEADERS)
            self.assertEqual(len(rows), 3)  # header + two sales
            self.assertEqual(rows[1][1:3], ["RTB #2", "30.00"])
            self.assertEqual(rows[2][1:3], ["RTB #3", "42.50"])

            workbook = self.read_workbook(session_path)
            sheet = workbook.active
            self.assertEqual(sheet.max_column, 3)
            self.assertEqual(sheet.max_row, 3)  # header + both sales in one session file
            self.assertEqual(sheet["A2"].value, "RTB #2")
            self.assertEqual(sheet["B2"].value, 30.0)
            self.assertEqual(sheet["B2"].number_format, '0.00 "€"')
            self.assertEqual(sheet["C2"].value, "hoch")
            self.assertEqual(sheet["A3"].value, "RTB #3")
            self.assertEqual(sheet["B3"].value, 42.5)
            workbook.close()

    def test_each_new_session_gets_next_number_on_same_day(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            csv_path = os.path.join(temp_dir, "ergebnisse.csv")
            xlsx_dir = os.path.join(temp_dir, "Ergebnisse")
            configured_xlsx = os.path.join(xlsx_dir, "ergebnisse.xlsx")
            writer = ResultWriter(csv_path, configured_xlsx)

            first = writer.start_session("2026-12-09T16:22:00+01:00")
            writer.write(self.record(timestamp="2026-12-09T16:23:00+01:00"))
            writer.write(self.record(timestamp="2026-12-09T16:24:00+01:00", spot="RTB #3", price=42.5))
            writer.end_session()

            second_writer = ResultWriter(csv_path, configured_xlsx)
            second = second_writer.start_session("2026-12-09T20:10:00+01:00")
            second_writer.write(self.record(timestamp="2026-12-09T20:11:00+01:00", spot="RTB #4", price=18.0))
            second_writer.end_session()

            self.assertEqual(os.path.basename(first), "09 Dezember 2026 - 001.xlsx")
            self.assertEqual(os.path.basename(second), "09 Dezember 2026 - 002.xlsx")
            self.assertEqual(set(os.listdir(xlsx_dir)), {
                "09 Dezember 2026 - 001.xlsx",
                "09 Dezember 2026 - 002.xlsx",
            })

            workbook = self.read_workbook(first)
            self.assertEqual(workbook.active.max_row, 3)
            self.assertEqual([workbook.active["A2"].value, workbook.active["A3"].value], ["RTB #2", "RTB #3"])
            workbook.close()

            workbook = self.read_workbook(second)
            self.assertEqual(workbook.active.max_row, 2)
            self.assertEqual(workbook.active["A2"].value, "RTB #4")
            workbook.close()

    def test_session_filename_uses_start_date_when_sales_cross_midnight(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            xlsx_dir = os.path.join(temp_dir, "Ergebnisse")
            writer = ResultWriter(os.path.join(temp_dir, "ergebnisse.csv"), os.path.join(xlsx_dir, "ergebnisse.xlsx"))
            path = writer.start_session("2026-11-17T23:59:00+01:00")
            writer.write(self.record(timestamp="2026-11-18T00:02:00+01:00"))
            writer.end_session()
            self.assertEqual(os.path.basename(path), "17 November 2026 - 001.xlsx")
            self.assertTrue(os.path.isfile(path))

    def test_direct_write_lazily_starts_one_session_for_legacy_callers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            xlsx_dir = os.path.join(temp_dir, "Ergebnisse")
            writer = ResultWriter(os.path.join(temp_dir, "ergebnisse.csv"), os.path.join(xlsx_dir, "ergebnisse.xlsx"))
            writer.write(self.record())
            first_path = writer.session_xlsx_path
            writer.write(self.record(spot="RTB #3", price=42.5))
            self.assertEqual(writer.session_xlsx_path, first_path)
            self.assertEqual(len(list(Path(xlsx_dir).glob("*.xlsx"))), 1)
            writer.end_session()

    def test_bare_legacy_xlsx_path_routes_to_ergebnisse_folder(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            old_cwd = os.getcwd()
            try:
                os.chdir(temp_dir)
                writer = ResultWriter(os.path.join(temp_dir, "ergebnisse.csv"), "ergebnisse.xlsx")
                path = writer.start_session("2026-11-17T20:00:00+01:00")
                writer.write(self.record())
                writer.end_session()
                self.assertEqual(os.path.dirname(path), os.path.join(temp_dir, "Ergebnisse"))
                self.assertTrue(os.path.isfile(os.path.join(
                    temp_dir, "Ergebnisse", "17 November 2026 - 001.xlsx"
                )))
            finally:
                os.chdir(old_cwd)

    def test_existing_files_are_preserved_and_next_session_number_is_used(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            xlsx_dir = os.path.join(temp_dir, "Ergebnisse")
            os.makedirs(xlsx_dir)
            old_path = os.path.join(xlsx_dir, "17 November 2026 - 001.xlsx")
            old = Workbook()
            old.active["A1"] = "Do not overwrite"
            old.save(old_path)
            old.close()

            writer = ResultWriter(os.path.join(temp_dir, "ergebnisse.csv"), os.path.join(xlsx_dir, "ergebnisse.xlsx"))
            new_path = writer.start_session("2026-11-17T20:00:00+01:00")
            writer.write(self.record())
            writer.end_session()
            self.assertEqual(os.path.basename(new_path), "17 November 2026 - 002.xlsx")

            preserved = load_workbook(old_path, data_only=True)
            self.assertEqual(preserved.active["A1"].value, "Do not overwrite")
            preserved.close()


if __name__ == "__main__":
    unittest.main()
