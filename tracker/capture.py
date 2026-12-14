"""Bildschirmaufnahme eines wählbaren Bereichs (via mss, Windows/mehrere Monitore)."""
import mss
from PIL import Image


class ScreenCapture:
    def __init__(self, region=None, monitor=1):
        self.sct = mss.mss()
        self.region = region  # (x, y, w, h) in Bildschirmpixeln oder None
        self.monitor = monitor

    def grab(self):
        if self.region:
            x, y, w, h = (int(v) for v in self.region)
            mon = {"left": x, "top": y, "width": w, "height": h}
        else:
            mon = self.sct.monitors[self.monitor]
        raw = self.sct.grab(mon)
        return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    def close(self):
        try:
            self.sct.close()
        except Exception:
            pass
