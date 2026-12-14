"""Reine, testbare Text-Parsing-Funktionen (kein OCR, kein Netzwerk).

Die Heuristiken sind auf das beschriebene Whatnot-UI abgestimmt:
- Titel unten links (lange Zeile)
- laufender/finaler Preis rechts
- nach Ende: "hat gewonnen!" / "Verkauft" + Endpreis

Preis-Regel (verbindlich): Ein Preis wird ausschließlich erkannt, wenn er im
Format „[Zahl] €" steht – Ziffern direkt vor dem Eurozeichen, Leerzeichen
optional, Dezimal-/Tausenderformate unterstützt. Kein reiner-Zahl-Fallback,
keine Präfixformen wie „€ 30", keine USD/EUR/Euro-Wörter.
"""
import re

SOLD_KEYWORDS_DEFAULT = ["hat gewonnen", "verkauft", "sold", "gewonnen"]

# Zahl-/Währungstoken: Ziffern plus optionale Punkte/Kommas.
_NUM = r"\d[\d.,]*"

# Zahl direkt gefolgt vom Eurozeichen (Leerzeichen optional). Nur das Eurozeichen
# (€) zählt – keine USD/EUR/Euro-Wörter. Gruppe 1 = Zahl, Gruppe 2 = " €"-Suffix.
_PRICE_SUFFIX = re.compile(
    rf"(?<![\w.,])({_NUM})(\s*€)",
    re.IGNORECASE,
)


def split_lines(text):
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def detect_sold(text, keywords=None):
    low = (text or "").lower()
    for kw in keywords or SOLD_KEYWORDS_DEFAULT:
        if kw.lower() in low:
            return True
    return False


def _to_float(token):
    """Normalisiert einen deutschen/englischen Zahlentoken zu float."""
    t = (token or "").strip().replace(" ", "")
    if not t:
        return None
    try:
        has_c = "," in t
        has_d = "." in t
        if has_c and has_d:
            if t.rfind(",") > t.rfind("."):
                return float(t.replace(".", "").replace(",", "."))  # 1.234,56
            return float(t.replace(",", ""))                        # 1,234.56
        if has_c:
            if t.count(",") == 1 and len(t) - t.rfind(",") - 1 == 3 and t[0] != ",":
                return float(t.replace(",", ""))                    # 1,234 (Tausender)
            return float(t.replace(",", "."))                       # 29,99
        if has_d:
            if t.count(".") == 1 and len(t) - t.rfind(".") - 1 == 3 and t[0] != ".":
                return float(t.replace(".", ""))                    # 1.234
            return float(t)                                         # 29.99
        return float(t)
    except ValueError:
        return None


def parse_price_line(line):
    """Erkennt einen Preis in einer einzelnen OCR-Zeile.

    Rückgabe (wert, rohtext) – wert ist float oder None. Nur das Muster
    „[Zahl] €" wird akzeptiert (Eurozeichen nach der Zahl).
    """
    m = _PRICE_SUFFIX.search(line or "")
    if m:
        val = _to_float(m.group(1))
        if val is not None:
            return val, m.group(0).strip()
    return None, None


def first_price(lines):
    for ln in lines:
        val, raw = parse_price_line(ln)
        if val is not None:
            return val, raw
    return None, None


def extract_title(lines, min_len=6):
    """Wählt den Spot-/Artikelnamen (längste Nicht-Preis-/Nicht-Verkauft-Zeile)."""
    candidates = []
    for ln in lines:
        s = (ln or "").strip()
        if not s or len(s) < min_len:
            continue
        if detect_sold(s):
            continue
        val, _ = parse_price_line(s)
        if val is not None and len(s) < 40:
            continue
        if re.fullmatch(r"[\d\s€$.,\-]+", s):
            continue
        candidates.append(s)
    if not candidates:
        return "", "niedrig"
    title = max(candidates, key=len)
    conf = "hoch" if len(title) >= 12 else "mittel"
    return title, conf
