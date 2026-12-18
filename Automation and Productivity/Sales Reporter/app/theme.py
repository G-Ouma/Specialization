"""Light and Dark colours. The styles themselves are in theme.qss, next to this file."""

import re
from pathlib import Path

from PySide6.QtWidgets import QLabel

ACCENT = "#3B82F6"
ACCENT_HOVER = "#2563EB"
SIDEBAR = "#25364B"
SIDEBAR_CONTROL = "#34485F"
SIDEBAR_MUTED = "#B6C2D1"
ERROR = "#DC2626"

SIDEBAR_COLORS = {
    "accent": ACCENT,
    "accent_hover": ACCENT_HOVER,
    "sidebar": SIDEBAR,
    "sidebar_control": SIDEBAR_CONTROL,
    "sidebar_muted": SIDEBAR_MUTED,
    "sidebar_border": "#4B6280",
}

PALETTES = {
    "Light": {"background": "#F4F6F9", "surface": "white", "text": "#25364B", "muted": "#64748B", "border": "#CBD5E1", "danger": "#B91C1C", "success": "#15803D", "error_background": "#FEF2F2"},
    "Dark": {"background": "#1E293B", "surface": "#334155", "text": "#F1F5F9", "muted": "#CBD5E1", "border": "#475569", "danger": "#FCA5A5", "success": "#86EFAC", "error_background": "#3F1D2B"},
}

APP_DIR = Path(__file__).resolve().parent
ASSETS = APP_DIR / "assets"
STYLESHEET_PATH = APP_DIR / "theme.qss"
PLACEHOLDER = re.compile(r"@([a-z_]+)")


def icon(name):
    """A stylesheet url() for an icon in app/assets (Qt wants forward slashes, even on Windows)."""
    return f"url({(ASSETS / name).as_posix()})"


def palette(theme):
    return PALETTES.get(theme, PALETTES["Light"])


def theme_values(theme):
    """Every @name that theme.qss may use, for one theme."""
    shade = "dark" if theme == "Dark" else "light"
    return {
        **SIDEBAR_COLORS,
        **palette(theme),
        "chevron_down": icon(f"chevron-down-{shade}.svg"),
        "chevron_up": icon(f"chevron-up-{shade}.svg"),
        "chevron_down_sidebar": icon("chevron-down-sidebar.svg"),
        "chevron_up_sidebar": icon("chevron-up-sidebar.svg"),
        "check": icon("check-white.svg"),
    }


def build_stylesheet(theme):
    """theme.qss with each @name replaced by the theme's colour or icon."""
    values = theme_values(theme)
    template = STYLESHEET_PATH.read_text(encoding="utf-8")

    def fill(match):
        name = match.group(1)
        if name not in values:
            raise KeyError(f"theme.qss uses @{name}, which theme.py doesn't define.")
        return values[name]

    return PLACEHOLDER.sub(fill, template)


def set_tone(label, tone=""):
    """Colour a status label through the stylesheet: "error", "success" or "" for normal text."""
    label.setProperty("tone", tone)
    # Qt only re-reads a property-based style when the widget is polished again.
    label.style().unpolish(label)
    label.style().polish(label)


def page_heading(text):
    """The large title at the top of each page."""
    heading = QLabel(text)
    heading.setObjectName("pageHeading")
    return heading
