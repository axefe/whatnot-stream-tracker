import unittest

from tracker import parser


class TestParsePrice(unittest.TestCase):
    def test_simple_euro(self):
        v, r = parser.parse_price_line("Endpreis: 30 €")
        self.assertEqual(v, 30.0)

    def test_euro_no_space(self):
        v, r = parser.parse_price_line("Endpreis: 30€")
        self.assertEqual(v, 30.0)

    def test_decimal_comma(self):
        v, r = parser.parse_price_line("Verkauft 29,99 €")
        self.assertAlmostEqual(v, 29.99)

    def test_decimal_comma_no_space(self):
        v, r = parser.parse_price_line("Verkauft 29,99€")
        self.assertAlmostEqual(v, 29.99)

    def test_thousands_dot(self):
        v, r = parser.parse_price_line("1.234,56 €")
        self.assertAlmostEqual(v, 1234.56)

    def test_big_unseparated(self):
        v, r = parser.parse_price_line("12500 €")
        self.assertEqual(v, 12500.0)

    def test_big_unseparated_with_label(self):
        v, r = parser.parse_price_line("Endpreis: 12500 €")
        self.assertEqual(v, 12500.0)

    # --- Abgelehnte Formen (verbindliche Regel: nur „[Zahl] €") ---

    def test_prefix_euro_rejected(self):
        v, r = parser.parse_price_line("€ 30")
        self.assertIsNone(v)

    def test_prefix_euro_no_space_rejected(self):
        v, r = parser.parse_price_line("€30")
        self.assertIsNone(v)

    def test_bare_number_rejected(self):
        v, r = parser.parse_price_line("30")
        self.assertIsNone(v)

    def test_usd_suffix_rejected(self):
        v, r = parser.parse_price_line("30 USD")
        self.assertIsNone(v)

    def test_usd_prefix_rejected(self):
        v, r = parser.parse_price_line("USD 30")
        self.assertIsNone(v)

    def test_eur_suffix_rejected(self):
        v, r = parser.parse_price_line("30 EUR")
        self.assertIsNone(v)

    def test_euro_word_rejected(self):
        v, r = parser.parse_price_line("30 Euro")
        self.assertIsNone(v)

    def test_dollar_sign_rejected(self):
        v, r = parser.parse_price_line("$30")
        self.assertIsNone(v)

    # --- Titel-/Spot-Ziffern dürfen nicht als Preis erfasst werden ---

    def test_title_is_not_a_price(self):
        v, r = parser.parse_price_line(
            "RTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19"
        )
        self.assertIsNone(v)

    def test_title_digits_no_euro(self):
        v, r = parser.parse_price_line("RTB #2 Halfcase UCC Stadium 25/26")
        self.assertIsNone(v)

    def test_bare_digits_with_hash(self):
        v, r = parser.parse_price_line("#19")
        self.assertIsNone(v)


class TestDetectSold(unittest.TestCase):
    def test_gewonnen(self):
        self.assertTrue(parser.detect_sold("username hat gewonnen!"))

    def test_verkauft(self):
        self.assertTrue(parser.detect_sold("Verkauft 30 €"))

    def test_negative(self):
        self.assertFalse(parser.detect_sold("RTB #2 Halfcase"))


class TestExtractTitle(unittest.TestCase):
    def test_longest_line(self):
        lines = [
            "username hat gewonnen!",
            "Verkauft 30 €",
            "RTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19",
        ]
        title, conf = parser.extract_title(lines)
        self.assertEqual(
            title, "RTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19"
        )
        self.assertEqual(conf, "hoch")

    def test_first_price_ignores_title_digits(self):
        # Der Titel enthält Ziffern (25/26, #19), darf aber keinen Preis liefern.
        lines = [
            "username hat gewonnen!",
            "RTB #2 Halfcase UCC Stadium 25/26 (6 Boxen) Base Random - #19",
            "Verkauft",
            "30 €",
        ]
        val, raw = parser.first_price(lines)
        self.assertEqual(val, 30.0)


if __name__ == "__main__":
    unittest.main()
