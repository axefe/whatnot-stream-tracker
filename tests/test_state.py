import unittest
from datetime import datetime, timezone

from tracker.state import AuctionTracker


class TestTracker(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 17, 12, 0, 0, tzinfo=timezone.utc)

    def test_single_sale_and_no_duplicate(self):
        t = AuctionTracker(["hat gewonnen", "verkauft"])
        r = t.process("RTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19\n30 €", self.now)
        self.assertIsNone(r)
        sold = "username hat gewonnen!\nVerkauft\nRTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19\n30 €"
        self.assertIsNone(t.process(sold, self.now))
        rec = t.process(sold, self.now)
        self.assertIsNotNone(rec)
        self.assertEqual(rec.price, 30.0)
        self.assertIn("RTB #2", rec.spot)
        # weitere Frames desselben Verkaufs dürfen keine Zeile mehr erzeugen
        self.assertIsNone(t.process(sold, self.now))

    def test_reset_before_next_sale(self):
        t = AuctionTracker(["hat gewonnen", "verkauft"], sold_confirm_frames=2, reset_after_frames=3)
        t.process("x\n30 €", self.now)
        t.process("hat gewonnen\n30 €", self.now)
        t.process("hat gewonnen\n30 €", self.now)  # -> record, awaiting_clear
        t.process("nichts", self.now)
        t.process("nichts", self.now)
        t.process("nichts", self.now)  # reset -> idle
        self.assertEqual(t.state, "idle")

        t.process("Naechster Titel XYZ 123\n40 €", self.now)
        self.assertIsNone(t.process("hat gewonnen\n40 €", self.now))
        rec = t.process("hat gewonnen\n40 €", self.now)
        self.assertIsNotNone(rec)
        self.assertEqual(rec.price, 40.0)
        self.assertEqual(rec.spot, "Naechster Titel XYZ 123")


if __name__ == "__main__":
    unittest.main()
