"""Zustandsmaschine: erkennt einen Verkauf und liefert genau einen Datensatz."""
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from . import parser


@dataclass
class SaleRecord:
    timestamp: str
    spot: str
    price: Optional[float]
    price_raw: str
    confidence: str
    notes: str


class AuctionTracker:
    """Übergänge: idle -> (verkauft erkannt) -> awaiting_clear -> idle.

    - Es wird erst ein Datensatz geschrieben, wenn "verkauft/gewonnen"
      `sold_confirm_frames` Mal in Folge erkannt wurde (vermeidet Einzel-Flacker).
    - Danach wird erst wieder aufgenommen, wenn das Overlay `reset_after_frames`
      Frames in Folge verschwunden ist (vermeidet Duplikate eines Verkaufs).
    """

    def __init__(
        self,
        sold_keywords=None,
        sold_confirm_frames=2,
        reset_after_frames=3,
        min_title_length=6,
    ):
        self.sold_keywords = sold_keywords or parser.SOLD_KEYWORDS_DEFAULT
        self.sold_confirm_frames = sold_confirm_frames
        self.reset_after_frames = reset_after_frames
        self.min_title_length = min_title_length
        self.state = "idle"
        self._sold_streak = 0
        self._clear_streak = 0
        self._last_title = ""
        self._last_price = None
        self._last_price_raw = ""
        self._sold_title = ""
        self._sold_price = None
        self._sold_price_raw = ""
        self._recent_keys = set()

    def process(self, text, now=None):
        now = now or datetime.now(timezone.utc)
        sold = parser.detect_sold(text, self.sold_keywords)
        lines = parser.split_lines(text)
        price, price_raw = parser.first_price(lines)
        title, _tconf = parser.extract_title(lines, self.min_title_length)

        if title:
            self._last_title = title
        if price is not None:
            self._last_price = price
            self._last_price_raw = price_raw

        record = None

        if self.state == "awaiting_clear":
            if sold:
                self._clear_streak = 0
            else:
                self._clear_streak += 1
                if self._clear_streak >= self.reset_after_frames:
                    self.state = "idle"
                    self._sold_streak = 0
                    self._sold_title = ""
                    self._sold_price = None
                    self._sold_price_raw = ""
        elif sold:
            self._sold_streak += 1
            if title:
                self._sold_title = title
            if price is not None:
                self._sold_price = price
                self._sold_price_raw = price_raw
            if self._sold_streak >= self.sold_confirm_frames:
                record = self._build_record(now)
                self.state = "awaiting_clear"
                self._clear_streak = 0
        else:
            self._sold_streak = 0

        return record

    def _build_record(self, now):
        ts = now.astimezone().isoformat(timespec="seconds")
        spot = self._sold_title or self._last_title or "(unbekannt)"
        price = self._sold_price if self._sold_price is not None else self._last_price
        price_raw = self._sold_price_raw or self._last_price_raw or ""
        notes = []
        conf = "hoch"

        if not spot or spot == "(unbekannt)":
            notes.append("Titel nicht erkannt")
            conf = "niedrig"
        elif len(spot) < self.min_title_length:
            notes.append("Titel sehr kurz/unvollständig")
            conf = "mittel"

        if price is None:
            notes.append("Endpreis nicht erkannt")
            conf = "niedrig"
        elif not price_raw:
            notes.append("Preis ohne Währungssymbol")
            if conf != "niedrig":
                conf = "mittel"

        # Zusätzliche Duplikat-Sperre innerhalb einer Minute (gleicher Spot + Preis)
        key = (spot, price, now.strftime("%Y-%m-%d %H:%M"))
        if key in self._recent_keys:
            return None
        self._recent_keys.add(key)
        if len(self._recent_keys) > 500:
            self._recent_keys = set()

        return SaleRecord(ts, spot, price, price_raw, conf, "; ".join(notes) or "OK")
