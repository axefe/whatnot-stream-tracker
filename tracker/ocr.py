"""OCR via Tesseract (pytesseract) with image preprocessing."""
from __future__ import annotations

import os
import threading

import pytesseract
from PIL import Image, ImageOps


# TESSDATA_PREFIX is process-wide. Serialize OCR calls while temporarily
# setting it so concurrent workers cannot inherit each other's data folder.
_TESSDATA_PREFIX_LOCK = threading.RLock()


def _configure(tesseract_cmd=None):
    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd


def preprocess(img, upscale=2):
    img = img.convert("L")  # grayscale
    if upscale and upscale > 1:
        img = img.resize((img.width * upscale, img.height * upscale), Image.LANCZOS)
    img = ImageOps.autocontrast(img)
    return img


def ocr_text(img, lang="deu+eng", psm=11, upscale=2, tesseract_cmd=None, tessdata_dir=None, timeout=None):
    """Recognize text; pass bundled tessdata through a safe subprocess environment.

    On Windows, pytesseract 0.3.13 tokenizes ``config`` with ``shlex`` in
    non-POSIX mode. Quotes around ``--tessdata-dir`` are then retained as part
    of the argument, so Tesseract looks for a directory whose name ends with a
    quote. Setting TESSDATA_PREFIX avoids putting a spaced path in that config
    string. The previous environment value is restored after each OCR call.
    """
    _configure(tesseract_cmd)
    img = preprocess(img, upscale)
    config = f"--psm {int(psm)}"
    kwargs = {}
    if timeout is not None:
        kwargs["timeout"] = max(1, int(timeout))

    data_path = None
    if tessdata_dir:
        data_path = os.path.abspath(os.fspath(tessdata_dir))

    with _TESSDATA_PREFIX_LOCK:
        previous_prefix = os.environ.get("TESSDATA_PREFIX")
        if data_path is not None:
            os.environ["TESSDATA_PREFIX"] = data_path
        try:
            return pytesseract.image_to_string(
                img,
                lang=lang,
                config=config,
                **kwargs,
            )
        finally:
            if data_path is not None:
                if previous_prefix is None:
                    os.environ.pop("TESSDATA_PREFIX", None)
                else:
                    os.environ["TESSDATA_PREFIX"] = previous_prefix
