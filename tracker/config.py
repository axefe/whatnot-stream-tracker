"""Laden/Speichern der Konfiguration (config.json)."""
import copy
import json
import os

DEFAULT_CONFIG = {
    "capture": {
        "monitor": 1,
        "region": None,               # [x, y, w, h] in Bildschirmpixeln
        "interval_seconds": 1.0,
        "save_debug_frames": False,
        "debug_dir": "debug_frames",
    },
    "ocr": {
        "tesseract_cmd": None,        # z. B. "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
        "tessdata_dir": None,         # optionaler Ordner mit deu/eng.traineddata
        "lang": "deu+eng",
        "psm": 11,                    # 11 = spärlicher Text (UI), 6 = Block, 7 = eine Zeile
        "upscale": 2,
    },
    "detection": {
        "sold_keywords": ["hat gewonnen", "verkauft", "sold", "gewonnen"],
        "sold_confirm_frames": 2,     # so viele Frames in Folge müssen "verkauft" zeigen
        "reset_after_frames": 3,      # so viele Frames ohne "verkauft", bis der nächste Verkauf zählt
        "min_title_length": 6,
    },
    "output": {
        "csv_path": "ergebnisse.csv",
        "xlsx_path": "Ergebnisse/ergebnisse.xlsx",  # eine XLSX-Datei je Tracking-Sitzung
        "log_path": "tracker.log",
    },
}


def _deep_merge(base, override):
    out = copy.deepcopy(base)
    for key, val in (override or {}).items():
        if isinstance(val, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], val)
        else:
            out[key] = val
    return out


def load_config(path="config.json"):
    cfg = {}
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    return _deep_merge(DEFAULT_CONFIG, cfg)


def save_config(path, config):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)
