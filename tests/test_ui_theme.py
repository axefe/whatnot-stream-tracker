"""Display-free checks for the v1.4.4 design tokens and GUI helpers."""
import re
import unittest
from pathlib import Path

from tracker.gui.formatting import format_duration, format_price
from tracker.gui.theme import THEMES, build_stylesheet

TOKEN_NAMES = {
    "window", "header", "surface", "surface_alt", "surface_hover", "border",
    "border_strong", "text", "muted", "faint", "accent", "accent_hover",
    "accent_ink", "accent_text", "accent_bg", "accent_line", "focus",
    "focus_on_accent", "success", "success_bg", "success_line", "danger",
    "danger_bg", "danger_line", "preview", "overlay", "glass", "glass_border",
    "key_bg", "key_border",
}


def _luminance(hex_color: str) -> float:
    value = hex_color.lstrip("#")
    channels = []
    for i in (0, 2, 4):
        c = int(value[i:i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _contrast(a: str, b: str) -> float:
    la, lb = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


class TestThemeTokens(unittest.TestCase):
    def test_both_themes_define_every_token_as_hex_or_rgba(self):
        for name, tokens in THEMES.items():
            with self.subTest(theme=name):
                self.assertEqual(set(tokens), TOKEN_NAMES)
                for key, value in tokens.items():
                    if value.startswith("rgba("):
                        match = re.fullmatch(r"rgba\((\d+), (\d+), (\d+), (\d+)\)", value)
                        self.assertIsNotNone(match, key)
                        self.assertTrue(all(0 <= int(channel) <= 255 for channel in match.groups()), key)
                    else:
                        self.assertRegex(value, r"^#[0-9a-f]{6}$", key)

    def test_text_pairs_meet_wcag_aa_for_body_text(self):
        pairs = [
            ("text", "surface_alt"), ("muted", "surface_alt"), ("faint", "surface_alt"),
            ("accent_text", "surface_alt"), ("success", "surface_alt"),
            ("danger", "surface"), ("accent_ink", "accent"),
        ]
        for name, tokens in THEMES.items():
            for fg, bg in pairs:
                with self.subTest(theme=name, pair=f"{fg} on {bg}"):
                    self.assertGreaterEqual(_contrast(tokens[fg], tokens[bg]), 4.5)

    def test_stylesheet_is_complete_for_each_theme(self):
        for name in THEMES:
            with self.subTest(theme=name):
                style = build_stylesheet(name, "Nunito")
                self.assertNotRegex(style, r"\$[a-z_]+")
                self.assertIn('font-family: "Nunito"', style)
                self.assertIn(THEMES[name]["surface_alt"], style)
                self.assertIn("QDialog#updateDialog", style)
                self.assertIn("QPushButton#primaryButton", style)
                self.assertIn("QFrame#navIndicator", style)
                self.assertIn("padding: 0 12px; min-height: 36px; max-height: 38px", style)
                self.assertIn("QFrame#themeSegmentIndicator", style)
                self.assertIn("QFrame#headerThemeControl", style)
                self.assertIn("QPushButton#headerThemeButton:checked", style)
                self.assertIn("border-radius: 18px", style)
                self.assertIn("border-radius: 20px", style)
                self.assertIn("min-width: 38px; max-width: 38px", style)
                self.assertNotIn("QLabel#brandName", style)
                self.assertNotIn("QLabel#themeTextLabel", style)
                self.assertIn("QLabel#footerDot[state=", style)
                self.assertIn("QLabel#previewImage[empty=", style)

    def test_unknown_theme_fails_loudly(self):
        with self.assertRaises(KeyError):
            build_stylesheet("neon", "Nunito")


class TestV3PackagingAssets(unittest.TestCase):
    def test_nunito_font_and_licenses_are_present_in_source_and_build_spec(self):
        root = Path(__file__).resolve().parents[1]
        font = root / "assets" / "fonts" / "Nunito-Variable.ttf"
        notice = root / "assets" / "fonts" / "OFL-Nunito.txt"
        spec = (root / "installer" / "build-assets" / "desktop_app.spec").read_text(encoding="utf-8")
        self.assertGreater(font.stat().st_size, 100_000)
        self.assertIn("SIL OPEN FONT LICENSE", notice.read_text(encoding="utf-8").upper())
        self.assertIn('"Nunito-Variable.ttf"', spec)
        self.assertIn('"OFL-Nunito.txt"', spec)

    def test_product_version_is_144_and_ui_is_v3(self):
        root = Path(__file__).resolve().parents[1]
        main = (root / "tracker" / "gui" / "main_window.py").read_text(encoding="utf-8")
        theme = (root / "tracker" / "gui" / "theme.py").read_text(encoding="utf-8")
        self.assertIn('APP_VERSION = "1.4.4"', main)
        self.assertIn("concept v3", theme)



class TestFormatting(unittest.TestCase):
    def test_duration_is_hh_mm_ss(self):
        self.assertEqual(format_duration(0), "00:00:00")
        self.assertEqual(format_duration(59.9), "00:00:59")
        self.assertEqual(format_duration(3725), "01:02:05")
        self.assertEqual(format_duration(-4), "00:00:00")

    def test_price_uses_german_notation(self):
        self.assertEqual(format_price(30), "30,00 €")
        self.assertEqual(format_price(42.5), "42,50 €")
        self.assertEqual(format_price(1234.5), "1.234,50 €")
        self.assertIsNotNone(re.match(r"^[\d.]+,\d{2} €$", format_price(9876.54)))


if __name__ == "__main__":
    unittest.main()
