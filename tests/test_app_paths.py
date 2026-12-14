import json
import tempfile
import unittest
from pathlib import Path

from tracker.app_paths import (
    bundled_ocr_paths,
    default_output_paths,
    initialize_user_config,
)


class TestDesktopPaths(unittest.TestCase):
    def test_first_run_uses_documents_for_results_and_user_data_for_log(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config_path, config = initialize_user_config(
                config_directory=root / "config",
                source_directory=root / "install",
                documents_dir=root / "Documents" / "Tracker",
                data_dir=root / "LocalData" / "Tracker",
            )

            outputs = config["output"]
            self.assertEqual(config_path, root / "config" / "config.json")
            self.assertEqual(
                outputs["csv_path"],
                str(root / "Documents" / "Tracker" / "ergebnisse.csv"),
            )
            self.assertEqual(
                outputs["xlsx_path"],
                str(root / "Documents" / "Tracker" / "Ergebnisse" / "ergebnisse.xlsx"),
            )
            self.assertEqual(
                outputs["log_path"],
                str(root / "LocalData" / "Tracker" / "tracker.log"),
            )
            self.assertEqual(config["ui"]["theme"], "dark")
            self.assertFalse(config["ui"]["reduce_motion"])
            self.assertTrue(config_path.is_file())

    def test_legacy_config_is_migrated_without_changing_relative_output_meaning(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            install = root / "old-install"
            install.mkdir()
            (install / "config.json").write_text(
                json.dumps({
                    "capture": {"region": [10, 20, 320, 180]},
                    "output": {
                        "csv_path": "old-results.csv",
                        "xlsx_path": "Ergebnisse/ergebnisse.xlsx",
                        "log_path": "tracker.log",
                    },
                }),
                encoding="utf-8",
            )

            config_path, config = initialize_user_config(
                config_directory=root / "new-user-config",
                source_directory=install,
                documents_dir=root / "Documents",
                data_dir=root / "LocalData",
            )

            self.assertEqual(config["capture"]["region"], [10, 20, 320, 180])
            # Resolve both sides so Windows 8.3 aliases (RUNNER~1) compare
            # equal to their long-name equivalents (runneradmin).
            expected_outputs = {
                "csv_path": install / "old-results.csv",
                "xlsx_path": install / "Ergebnisse" / "ergebnisse.xlsx",
                "log_path": install / "tracker.log",
            }
            for key, expected_path in expected_outputs.items():
                with self.subTest(output=key):
                    self.assertEqual(
                        Path(config["output"][key]).resolve(),
                        expected_path.resolve(),
                    )
            self.assertTrue(config_path.is_file())

    def test_existing_user_config_is_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            config_dir = root / "config"
            config_dir.mkdir()
            config_path = config_dir / "config.json"
            original = {
                "ui": {"theme": "light", "reduce_motion": True},
                "output": {"csv_path": str(root / "custom.csv")},
            }
            config_path.write_text(json.dumps(original), encoding="utf-8")
            original_text = config_path.read_text(encoding="utf-8")

            loaded_path, config = initialize_user_config(
                config_directory=config_dir,
                source_directory=root / "install",
            )

            self.assertEqual(loaded_path, config_path)
            self.assertEqual(config["ui"]["theme"], "light")
            self.assertTrue(config["ui"]["reduce_motion"])
            self.assertEqual(config["output"]["csv_path"], str(root / "custom.csv"))
            self.assertEqual(config_path.read_text(encoding="utf-8"), original_text)

    def test_bundled_ocr_paths_are_discovered(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            runtime = root / "runtime" / "tesseract"
            data = runtime / "tessdata"
            data.mkdir(parents=True)
            exe = runtime / "tesseract.exe"
            exe.write_bytes(b"stub")
            (data / "deu.traineddata").write_bytes(b"deu")
            (data / "eng.traineddata").write_bytes(b"eng")

            executable, tessdata = bundled_ocr_paths(root)

            self.assertEqual(executable, str(exe))
            self.assertEqual(tessdata, str(data))

    def test_default_paths_keep_expected_names(self):
        with tempfile.TemporaryDirectory() as temp:
            paths = default_output_paths(Path(temp) / "Documents", Path(temp) / "Local")
            self.assertTrue(paths["csv_path"].endswith("ergebnisse.csv"))
            self.assertEqual(Path(paths["xlsx_path"]).parts[-2:], ("Ergebnisse", "ergebnisse.xlsx"))
            self.assertTrue(paths["log_path"].endswith("tracker.log"))


if __name__ == "__main__":
    unittest.main()
