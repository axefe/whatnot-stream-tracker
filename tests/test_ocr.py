import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from tracker.ocr import ocr_text


class TestOcrRuntime(unittest.TestCase):
    def test_tessdata_path_with_spaces_uses_environment_not_quoted_config(self):
        with tempfile.TemporaryDirectory(prefix="ocr tessdata with spaces ") as temp:
            tessdata = Path(temp) / "tessdata folder"
            tessdata.mkdir()
            expected_path = os.path.abspath(os.fspath(tessdata))
            observed = {}
            image = Image.new("RGB", (8, 8), "white")

            def fake_image_to_string(image, lang, config, **kwargs):
                observed["prefix"] = os.environ.get("TESSDATA_PREFIX")
                observed["config"] = config
                observed["lang"] = lang
                observed["kwargs"] = kwargs
                return "recognized text"

            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("TESSDATA_PREFIX", None)
                with patch(
                    "tracker.ocr.pytesseract.image_to_string",
                    side_effect=fake_image_to_string,
                ):
                    result = ocr_text(
                        image,
                        lang="deu+eng",
                        psm=11,
                        upscale=1,
                        tessdata_dir=tessdata,
                        timeout=7,
                    )

                self.assertNotIn("TESSDATA_PREFIX", os.environ)

            self.assertEqual(result, "recognized text")
            self.assertEqual(observed["prefix"], expected_path)
            self.assertEqual(observed["config"], "--psm 11")
            self.assertNotIn("--tessdata-dir", observed["config"])
            self.assertEqual(observed["lang"], "deu+eng")
            self.assertEqual(observed["kwargs"], {"timeout": 7})

    def test_tessdata_prefix_is_restored_if_ocr_raises(self):
        with tempfile.TemporaryDirectory(prefix="ocr tessdata ") as temp:
            tessdata = Path(temp) / "tessdata"
            tessdata.mkdir()
            image = Image.new("RGB", (8, 8), "white")

            with patch.dict(os.environ, {"TESSDATA_PREFIX": "previous-data-folder"}):
                with patch(
                    "tracker.ocr.pytesseract.image_to_string",
                    side_effect=RuntimeError("simulated OCR failure"),
                ):
                    with self.assertRaisesRegex(RuntimeError, "simulated OCR failure"):
                        ocr_text(image, upscale=1, tessdata_dir=tessdata)

                self.assertEqual(os.environ.get("TESSDATA_PREFIX"), "previous-data-folder")


if __name__ == "__main__":
    unittest.main()
