"""Design tokens and Qt stylesheet for the Whatnot Stream Tracker UI/UX concept v3.

This module deliberately has no Qt imports, allowing palette, contrast, and
stylesheet tests to run without a display server.
"""
from __future__ import annotations

from string import Template

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "window": "#0e1014",
        "header": "#13161b",
        "surface": "#161a20",
        "surface_alt": "#1c2129",
        "surface_hover": "#252b34",
        "border": "#262d36",
        "border_strong": "#363e4a",
        "text": "#f4f5f7",
        "muted": "#a7b0ba",
        "faint": "#8a94a0",
        "accent": "#f2bf26",
        "accent_hover": "#ffd34c",
        "accent_ink": "#15150f",
        "accent_text": "#f2bf26",
        "accent_bg": "rgba(242, 191, 38, 31)",
        "accent_line": "rgba(242, 191, 38, 102)",
        "focus": "#f2bf26",
        "focus_on_accent": "#f4f5f7",
        "success": "#6fcb96",
        "success_bg": "rgba(111, 203, 150, 31)",
        "success_line": "rgba(111, 203, 150, 102)",
        "danger": "#e8837b",
        "danger_bg": "rgba(232, 131, 123, 31)",
        "danger_line": "rgba(232, 131, 123, 107)",
        "preview": "#0a0c0f",
        "overlay": "rgba(8, 10, 13, 158)",
        "glass": "rgba(24, 28, 35, 245)",
        "glass_border": "rgba(255, 255, 255, 30)",
        "key_bg": "#303741",
        "key_border": "rgba(255, 255, 255, 40)",
    },
    "light": {
        "window": "#f4f5f7",
        "header": "#ffffff",
        "surface": "#ffffff",
        "surface_alt": "#f0f2f5",
        "surface_hover": "#e6eaef",
        "border": "#e1e5ea",
        "border_strong": "#cbd2da",
        "text": "#14171c",
        "muted": "#5b6570",
        "faint": "#646e79",
        "accent": "#f2bf26",
        "accent_hover": "#ffcb3d",
        "accent_ink": "#15150f",
        "accent_text": "#8a6500",
        "accent_bg": "rgba(242, 191, 38, 46)",
        "accent_line": "rgba(138, 101, 0, 97)",
        "focus": "#8a6500",
        "focus_on_accent": "#14171c",
        "success": "#1f7a4d",
        "success_bg": "rgba(31, 122, 77, 26)",
        "success_line": "rgba(31, 122, 77, 97)",
        "danger": "#b3413b",
        "danger_bg": "rgba(179, 65, 59, 23)",
        "danger_line": "rgba(179, 65, 59, 97)",
        "preview": "#e7eaee",
        "overlay": "rgba(20, 23, 28, 102)",
        "glass": "rgba(24, 28, 35, 245)",
        "glass_border": "rgba(255, 255, 255, 30)",
        "key_bg": "#303741",
        "key_border": "rgba(255, 255, 255, 40)",
    },
}

# String.Template makes a missing token fail at startup and in the tests.
_STYLESHEET = Template("""
QMainWindow, QWidget#appCentral { background: $window; }
QWidget { color: $text; font-family: \"$font\"; font-size: 14px; }
QFrame#topBar { background: $header; border-bottom: 1px solid $border; }
QFrame#navBar { background: $surface_alt; border: 1px solid $border; border-radius: 16px; }
QFrame#navIndicator { background: $surface_hover; border: 1px solid $border_strong; border-radius: 12px; }
QPushButton#navButton { color: $muted; background: transparent; border: 1px solid transparent; border-radius: 12px; padding: 0 12px; min-height: 36px; max-height: 38px; font-size: 13px; font-weight: 700; }
QPushButton#navButton:hover { color: $text; background: $surface_hover; border-color: transparent; }
QPushButton#navButton:checked { color: $text; background: transparent; font-weight: 900; }
QPushButton#navButton:focus { border: 1px solid $focus; }

QPushButton { color: $text; background: $surface_alt; border: 1px solid $border; border-radius: 12px; padding: 7px 14px; min-height: 36px; font-size: 14px; font-weight: 800; }
QPushButton:hover { background: $surface_hover; border-color: $border_strong; }
QPushButton:pressed { background: $border; }
QPushButton:focus { border: 2px solid $focus; }
QPushButton:disabled { color: $faint; background: $surface; border-color: $border; }

QFrame#headerThemeControl { background: $surface_alt; border: 1px solid $border; border-radius: 14px; }
QPushButton#headerThemeButton { color: $muted; background: transparent; border: 1px solid transparent; border-radius: 18px; padding: 0; min-width: 36px; max-width: 36px; min-height: 36px; max-height: 36px; }
QPushButton#headerThemeButton:hover { color: $text; background: $surface_hover; border-color: $border; }
QPushButton#headerThemeButton:checked { color: $accent_ink; background: $accent; border-color: $accent; }
QPushButton#headerThemeButton:checked:hover { background: $accent_hover; border-color: $accent_hover; }
QPushButton#headerThemeButton:focus { border: 2px solid $focus; }

QPushButton#primaryButton { color: $accent_ink; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $accent_hover, stop:1 $accent); border: 1px solid $accent; border-radius: 14px; padding: 8px 20px; min-height: 50px; font-size: 16px; font-weight: 900; }
QPushButton#primaryButton:hover { background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 $accent_hover, stop:1 $accent_hover); border-color: $accent_hover; margin-top: -1px; }
QPushButton#primaryButton:pressed { background: $accent; padding-top: 9px; padding-bottom: 7px; margin-top: 1px; }
QPushButton#primaryButton:focus { border: 2px solid $focus_on_accent; }
QPushButton#primaryButton:disabled { color: $faint; background: $surface_alt; border-color: $border; }

QPushButton#secondaryButton { color: $text; background: $surface_alt; border-color: $border; }
QPushButton#secondaryButton:hover { background: $surface_hover; border-color: $border_strong; }
QPushButton#dangerButton { color: $danger; background: $surface_alt; border-color: $border; }
QPushButton#dangerButton:hover { color: $danger; background: $danger_bg; border-color: $danger_line; }
QPushButton#quietButton { color: $muted; background: transparent; border-color: transparent; }
QPushButton#quietButton:hover { color: $text; background: $surface_alt; border-color: $border; }

QLabel#pageTitle { color: $text; font-size: 28px; font-weight: 900; }
QLabel#pageSubtitle { color: $muted; font-size: 14px; }
QLabel#bodyCopy, QLabel#settingsHint, QLabel#screenHint { color: $muted; font-size: 13px; }
QLabel#trackTitle { color: $text; font-size: 26px; font-weight: 900; }
QLabel#trackDescription { color: $muted; font-size: 14px; }
QLabel#trackDescription[state=\"error\"] { color: $danger; }

QFrame#heroCard, QFrame#settingsGroup, QFrame#previewFrame, QFrame#lastSalePanel, QFrame#outputCard { background: $surface; border: 1px solid $border; border-radius: 20px; }
QFrame#heroContent { background: transparent; border: 0; }
QFrame#statusStrip[state=\"ready\"] { background: $accent_line; border: 0; }
QFrame#statusStrip[state=\"running\"] { background: $success; border: 0; }
QFrame#statusStrip[state=\"paused\"] { background: $accent; border: 0; }
QFrame#statusStrip[state=\"stopping\"] { background: $faint; border: 0; }
QFrame#statusStrip[state=\"error\"] { background: $danger; border: 0; }
QFrame#statusBadge { color: $muted; background: $surface_alt; border: 1px solid $border; border-radius: 999px; }
QLabel#statusBadgeText { color: $muted; background: transparent; border: 0; font-size: 13px; font-weight: 900; }
QLabel#statusDot { color: $muted; background: transparent; border: 0; font-size: 10px; }
QFrame#statusBadge[state=\"running\"] { background: $success_bg; border-color: $success_line; }
QLabel#statusBadgeText[state=\"running\"], QLabel#statusDot[state=\"running\"] { color: $success; }
QFrame#statusBadge[state=\"paused\"] { background: $accent_bg; border-color: $accent_line; }
QLabel#statusBadgeText[state=\"paused\"], QLabel#statusDot[state=\"paused\"] { color: $accent_text; }
QFrame#statusBadge[state=\"error\"] { background: $danger_bg; border-color: $danger_line; }
QLabel#statusBadgeText[state=\"error\"], QLabel#statusDot[state=\"error\"] { color: $danger; }
QLabel#statusBadgeText[state=\"stopping\"], QLabel#statusDot[state=\"stopping\"] { color: $muted; }

QLabel#stepCircle { color: $faint; background: $surface_alt; border: 1.5px solid $border_strong; border-radius: 13px; min-width: 24px; max-width: 24px; min-height: 24px; max-height: 24px; font-size: 12px; font-weight: 900; }
QLabel#stepCircle[state=\"current\"] { color: $accent_text; background: $surface_alt; border: 2px solid $accent; }
QLabel#stepCircle[state=\"done\"] { color: $accent_ink; background: $accent; border-color: $accent; }
QLabel#stepCircle[state=\"error\"] { color: $danger; background: $danger_bg; border-color: $danger; }
QLabel#stepLabel { color: $faint; font-size: 12px; font-weight: 800; }
QLabel#stepLabel[state=\"current\"], QLabel#stepLabel[state=\"done\"] { color: $text; }
QLabel#stepLabel[state=\"error\"] { color: $danger; }
QFrame#stepLine { background: $border_strong; border: 0; border-radius: 1px; min-width: 22px; max-width: 22px; min-height: 2px; max-height: 2px; }
QFrame#stepLine[state=\"done\"] { background: $accent; }

QFrame#regionChip { background: $surface_alt; border: 1px dashed $border_strong; border-radius: 10px; }
QFrame#regionChip[hasRegion=\"true\"] { border-style: solid; border-color: $accent_line; }
QLabel#regionIcon { background: transparent; }
QLabel#regionSummary, QLabel#previewRegionLabel { color: $muted; font-size: 13px; font-weight: 800; }
QLabel#settingsValue { color: $text; background: $surface_alt; border: 1px solid $border; border-radius: 10px; padding: 8px 12px; font-weight: 800; }

QFrame#statTile { background: $surface_alt; border: 1px solid $border; border-radius: 16px; }
QLabel#statLabel { color: $faint; font-size: 11px; font-weight: 900; letter-spacing: 0.4px; }
QLabel#statValue { color: $text; font-size: 34px; font-weight: 900 }
QLabel#statHint { color: $muted; font-size: 12px; }

QLabel#cardEyebrow { color: $faint; font-size: 11px; font-weight: 900; letter-spacing: 0.7px; }
QLabel#saleSpot { color: $text; font-size: 17px; font-weight: 800; }
QLabel#salePrice { color: $text; font-size: 32px; font-weight: 900 }
QLabel#salePrice[state=\"missing\"] { color: $muted; font-size: 17px; font-weight: 700; }
QLabel#confidenceChip { color: $muted; background: $surface_alt; border: 1px solid $border; border-radius: 999px; padding: 4px 10px; font-size: 12px; font-weight: 800; }
QLabel#confidenceChip[state=\"high\"] { color: $success; background: $success_bg; border-color: $success_line; }
QLabel#confidenceChip[state=\"medium\"] { color: $accent_text; background: $accent_bg; border-color: $accent_line; }
QLabel#lastSaleHint { color: $muted; font-size: 13px; }
QFrame#lastSalePanel[flash=\"on\"] { border: 1px solid $accent; }

QLabel#outputPath { color: $muted; font-size: 13px; }
QFrame#formatTile { background: $surface_alt; border: 1px solid $border; border-radius: 12px; }
QLabel#formatTitle { color: $text; font-size: 13px; font-weight: 900; }
QLabel#formatHint { color: $muted; font-size: 11px; }

QFrame#stageHeader { background: transparent; border: 0; }
QFrame#liveBadge { background: $success_bg; border: 1px solid $success_line; border-radius: 999px; }
QFrame#liveBadge[state=\"idle\"] { background: $surface_alt; border-color: $border; }
QLabel#liveLabel { color: $success; font-size: 12px; font-weight: 900; }
QLabel#liveLabel[state=\"idle\"] { color: $muted; }
QLabel#previewImage { color: $faint; background: $preview; border: 1px solid $border; border-radius: 16px; padding: 8px; font-size: 14px; }
QLabel#previewImage[empty=\"true\"] { color: $muted; background: transparent; border: 1.5px dashed $border_strong; }
QFrame#previewFrame { background: $surface; }

QFrame#settingsGroup { padding: 0; }
QLabel#groupIcon { background: $accent_bg; border: 1px solid $accent_line; border-radius: 11px; }
QLabel#groupTitle { color: $text; font-size: 16px; font-weight: 900; }
QLabel#groupDescription { color: $muted; font-size: 13px; }
QLabel#rowLabel { color: $text; font-size: 14px; font-weight: 800; }
QLabel#settingsHint { font-size: 12px; }
QFrame#settingsSeparator { background: $border; border: 0; min-height: 1px; max-height: 1px; }
QLineEdit { color: $text; background: $surface_alt; border: 1px solid $border; border-radius: 10px; padding: 7px 11px; min-height: 34px; }
QLineEdit:focus { border: 2px solid $focus; }
QDoubleSpinBox { color: $text; background: $surface_alt; border: 1px solid $border; border-radius: 10px; padding: 7px 11px; min-height: 34px; min-width: 100px; }
QDoubleSpinBox:focus { border: 2px solid $focus; }
QDoubleSpinBox:disabled, QLineEdit:disabled { color: $faint; }
QScrollArea#settingsScroll, QScrollArea#settingsScroll QWidget#scrollContents { background: transparent; border: 0; }
QScrollBar:vertical { width: 10px; background: transparent; margin: 3px; }
QScrollBar::handle:vertical { min-height: 24px; background: $border_strong; border-radius: 4px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

QFrame#themeSegment { background: $surface_alt; border: 1px solid $border; border-radius: 24px; }
QFrame#themeSegmentIndicator { background: $accent; border: 0; border-radius: 20px; }
QPushButton#segmentButton { color: $muted; background: transparent; border: 1px solid transparent; border-radius: 20px; padding: 0; min-width: 38px; max-width: 38px; min-height: 38px; max-height: 38px; }
QPushButton#segmentButton:hover { color: $text; background: $surface_hover; }
QPushButton#segmentButton:checked { color: $accent_ink; background: transparent; font-weight: 900; }
QPushButton#segmentButton:focus { border: 1px solid $focus; border-radius: 20px; }

QLabel#updatesStatus { color: $muted; font-size: 12px; }
QPushButton#updateCheckButton { min-width: 176px; }
QLabel#versionLabel { color: $faint; font-size: 12px; font-weight: 800; white-space: nowrap; }
QLabel#footerMessage { color: $muted; font-size: 13px; font-weight: 700; }
QLabel#footerDot { color: $faint; font-size: 10px; }
QLabel#footerDot[state=\"ok\"] { color: $success; }
QLabel#footerDot[state=\"warn\"] { color: $accent_text; }
QLabel#footerDot[state=\"err\"] { color: $danger; }
QFrame#bottomBar { background: $header; border-top: 1px solid $border; }

QDialog#updateDialog { color: $text; background: $window; border: 1px solid $border; border-radius: 18px; }
QLabel#updateTitle { color: $text; font-size: 22px; font-weight: 900; }
QLabel#updateNotesHeading { color: $text; font-size: 13px; font-weight: 800; }
QLabel#updateStatusLabel { color: $muted; font-size: 12px; }
QPlainTextEdit#updateNotes { color: $text; background: $surface_alt; border: 1px solid $border; border-radius: 12px; padding: 9px; selection-background-color: $accent; }
QProgressBar#updateProgressBar { color: $text; background: $surface_alt; border: 1px solid $border; border-radius: 8px; min-height: 18px; text-align: center; }
QProgressBar#updateProgressBar::chunk { background: $accent; border-radius: 7px; }
QToolTip { color: $text; background: $surface; border: 1px solid $border; border-radius: 8px; padding: 6px; }
""")


def build_stylesheet(theme_name: str, font_family: str) -> str:
    """Return the complete Qt stylesheet for one theme.

    Raises KeyError for an unknown theme or missing token instead of silently
    shipping an incomplete style.
    """
    tokens = dict(THEMES[theme_name])
    tokens["font"] = font_family
    return _STYLESHEET.substitute(tokens)
