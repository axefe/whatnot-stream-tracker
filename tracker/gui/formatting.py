"""Pure formatting helpers for the GUI (no Qt import, testable without a display)."""
from __future__ import annotations


def format_duration(seconds: float) -> str:
    """Session clock as HH:MM:SS; negative input is shown as 00:00:00."""
    total = max(0, int(seconds))
    hours, rest = divmod(total, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def format_price(value: float) -> str:
    """German price notation, e.g. 1234.5 -> '1.234,50 €'."""
    english = f"{value:,.2f}"
    german = english.translate(str.maketrans({",": ".", ".": ","}))
    return f"{german} €"
