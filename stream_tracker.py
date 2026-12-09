"""Whatnot Stream-Tracker – Kommandozeilen-Einstieg (Windows 11).

Befehle:
    python stream_tracker.py select-region   # Bereich per Maus wählen
    python stream_tracker.py test            # einmal lesen + OCR anzeigen
    python stream_tracker.py run             # Dauer-Überwachung starten (Strg+C beendet)
"""
import argparse
import logging
import os
import sys
import time

from tracker import parser
from tracker.config import load_config, save_config
from tracker.state import AuctionTracker
from tracker.writer import ResultWriter


def setup_logging(log_path):
    logger = logging.getLogger("tracker")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    if log_path:
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def _get_capture(config):
    from tracker.capture import ScreenCapture

    return ScreenCapture(region=config["capture"]["region"], monitor=config["capture"]["monitor"])


def _get_ocr(config):
    from tracker.ocr import ocr_text

    return ocr_text, config["ocr"]


def cmd_select_region(args):
    from region_selector import select_region

    region = select_region()
    if region is None:
        print("Abgebrochen – keine Region gewählt.")
        return 0
    config = load_config(args.config)
    config["capture"]["region"] = list(region)
    save_config(args.config, config)
    print(f"Region gespeichert: {list(region)} -> {args.config}")
    return 0


def cmd_test(args):
    config = load_config(args.config)
    region = config["capture"]["region"]
    if not region:
        print("Keine Region konfiguriert. Zuerst: python stream_tracker.py select-region")
        return 1
    cap = _get_capture(config)
    ocr_text, ocr_cfg = _get_ocr(config)
    frame = cap.grab()
    frame.save("test_frame.png")
    text = ocr_text(
        frame,
        lang=ocr_cfg["lang"],
        psm=ocr_cfg["psm"],
        upscale=ocr_cfg["upscale"],
        tesseract_cmd=ocr_cfg["tesseract_cmd"],
        tessdata_dir=ocr_cfg.get("tessdata_dir"),
    )
    print("=== OCR-Text ===")
    print(text)
    lines = parser.split_lines(text)
    sold = parser.detect_sold(text, config["detection"]["sold_keywords"])
    price, price_raw = parser.first_price(lines)
    title, conf = parser.extract_title(lines, config["detection"]["min_title_length"])
    print("=== Analyse ===")
    print("Verkauft erkannt:", sold)
    print("Preis:", price, "| Roh:", price_raw)
    print("Titel:", title, "| Konfidenz:", conf)
    print("Screenshot gespeichert als test_frame.png")
    cap.close()
    return 0


def cmd_run(args):
    config = load_config(args.config)
    region = config["capture"]["region"]
    if not region:
        print("Keine Region konfiguriert. Starte Regionsauswahl ...")
        from region_selector import select_region

        region = select_region()
        if region is None:
            print("Abgebrochen.")
            return 1
        config["capture"]["region"] = list(region)
        save_config(args.config, config)

    logger = setup_logging(config["output"]["log_path"])
    cap = _get_capture(config)
    ocr_text, ocr_cfg = _get_ocr(config)
    writer = ResultWriter(config["output"]["csv_path"], config["output"]["xlsx_path"])
    tracker = AuctionTracker(
        sold_keywords=config["detection"]["sold_keywords"],
        sold_confirm_frames=config["detection"]["sold_confirm_frames"],
        reset_after_frames=config["detection"]["reset_after_frames"],
        min_title_length=config["detection"]["min_title_length"],
    )
    interval = config["capture"]["interval_seconds"]
    debug = config["capture"]["save_debug_frames"]
    debug_dir = config["capture"]["debug_dir"]
    if debug:
        os.makedirs(debug_dir, exist_ok=True)

    print(f"Überwache Bereich {tuple(region)}. Alle {interval}s wird gelesen. Strg+C beendet.")
    logger.info("Start Überwachung, Region=%s", tuple(region))
    i = 0
    try:
        session_path = writer.start_session()
        logger.info("Excel-Sitzung gestartet: %s", session_path)
        while True:
            frame = cap.grab()
            text = ocr_text(
                frame,
                lang=ocr_cfg["lang"],
                psm=ocr_cfg["psm"],
                upscale=ocr_cfg["upscale"],
                tesseract_cmd=ocr_cfg["tesseract_cmd"],
                tessdata_dir=ocr_cfg.get("tessdata_dir"),
            )
            if debug:
                frame.save(os.path.join(debug_dir, f"frame_{i:05d}.png"))
            record = tracker.process(text)
            if record is not None:
                writer.write(record)
                print(
                    f"[{record.timestamp}] VERKAUFT: {record.spot} "
                    f"-> {record.price} EUR ({record.confidence})"
                )
                logger.info(
                    "Verkauf erfasst: Spot=%r Preis=%r Konfidenz=%s",
                    record.spot,
                    record.price,
                    record.confidence,
                )
            i += 1
            time.sleep(interval)
    except KeyboardInterrupt:
        print("\nBeendet.")
    finally:
        try:
            writer.end_session()
        finally:
            cap.close()
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Whatnot Stream-Tracker (Windows 11)")
    ap.add_argument("--config", default="config.json", help="Pfad zur Konfigurationsdatei")
    sub = ap.add_subparsers(dest="command")
    sub.add_parser("run", help="Überwachung starten")
    sub.add_parser("test", help="Einmal lesen + OCR anzeigen")
    sub.add_parser("select-region", help="Auktionsbereich per Maus wählen")

    args = ap.parse_args(argv)
    if args.command == "run":
        return cmd_run(args)
    if args.command == "test":
        return cmd_test(args)
    if args.command == "select-region":
        return cmd_select_region(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
