"""Light and Dark colours and the stylesheet built from them."""

from PySide6.QtWidgets import QLabel

ACCENT = "#3B82F6"
ACCENT_HOVER = "#2563EB"
SIDEBAR = "#25364B"
SIDEBAR_CONTROL = "#34485F"
SIDEBAR_MUTED = "#B6C2D1"
ERROR = "#DC2626"

PALETTES = {
    "Light": {"background": "#F4F6F9", "surface": "white", "text": "#25364B", "muted": "#64748B", "border": "#CBD5E1", "danger": "#B91C1C", "error_background": "#FEF2F2"},
    "Dark": {"background": "#1E293B", "surface": "#334155", "text": "#F1F5F9", "muted": "#CBD5E1", "border": "#475569", "danger": "#FCA5A5", "error_background": "#3F1D2B"},
}


def palette(theme):
    return PALETTES.get(theme, PALETTES["Light"])


def build_stylesheet(theme):
    colors = palette(theme)
    background, surface, text, muted, border = (colors[key] for key in ("background", "surface", "text", "muted", "border"))
    danger, error_background = colors["danger"], colors["error_background"]

    return f"""
        QWidget {{ color: {text}; }}
        QMainWindow, QDialog, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {background}; }}
        QListWidget {{ background: {SIDEBAR}; color: white; border: none; padding: 12px; font-size: 14px; }}
        QListWidget::item {{ padding: 14px 10px; border-radius: 5px; }}
        QListWidget::item:selected {{ background: {ACCENT}; }}
        QFrame#metricCard {{ background: {surface}; border-radius: 8px; }}
        QLabel#metricTitle {{ color: {muted}; font-size: 13px; }}
        QLabel#metricValue {{ color: {text}; font-size: 23px; font-weight: bold; }}
        QPushButton {{ background: {ACCENT}; color: white; padding: 9px 18px; border: none; border-radius: 5px; }}
        QPushButton:hover {{ background: {ACCENT_HOVER}; }}
        QPushButton#linkButton {{ background: transparent; color: {ACCENT}; padding: 4px 0; text-align: left; }}
        QPushButton#linkButton:hover {{ background: transparent; color: {ACCENT_HOVER}; text-decoration: underline; }}
        QPushButton:disabled {{ background: {border}; color: {muted}; }}
        QLineEdit, QComboBox, QSpinBox, QDateEdit {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 5px; padding: 10px; font-size: 14px; }}
        QComboBox QAbstractItemView {{ background: {surface}; color: {text}; selection-background-color: {ACCENT}; selection-color: white; }}
        QTableWidget {{ background: {surface}; color: {text}; border: 1px solid {border}; border-radius: 5px; gridline-color: {border}; selection-background-color: {ACCENT}; selection-color: white; }}
        QLabel#errorBanner {{ background: {error_background}; color: {danger}; border: 1px solid {danger}; border-radius: 6px; padding: 10px 12px; }}
        QWidget#sidebar {{ background: {SIDEBAR}; }}
        QLabel#sidebarLabel {{ color: {SIDEBAR_MUTED}; background: transparent; padding: 8px 22px 4px; font-size: 12px; }}
        QComboBox#themeSelector {{ background: {SIDEBAR_CONTROL}; color: white; border: 1px solid #4B6280; padding: 8px 10px; }}
        QComboBox#themeSelector QAbstractItemView {{ background: {SIDEBAR_CONTROL}; color: white; selection-background-color: {ACCENT}; selection-color: white; }}
        QHeaderView::section {{ background: {background}; color: {muted}; border: none; border-bottom: 1px solid {border}; padding: 6px; font-weight: bold; }}
    """


def page_heading(text):
    """The large title at the top of each page."""
    heading = QLabel(text)
    heading.setStyleSheet("font-size: 26px; font-weight: bold;")
    return heading
