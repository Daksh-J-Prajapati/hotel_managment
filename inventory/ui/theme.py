"""Futuristic neon theme QSS + category colors.

A dark "sci-fi console" look: deep-space background, neon cyan/violet accents,
LED-style chips and glowing focus states. Glow halos themselves are applied as
QGraphicsDropShadowEffects in effects.py (QSS can't do box-shadow).
"""

from __future__ import annotations

from ..resources import resource_path

# Fonts resolved at runtime by load_fonts() (fall back to system families):
#   GAME_FONT — gamified display font (Orbitron), headers/numbers only.
#   UI_FONT   — professional body/data font (Inter), everything else.
GAME_FONT = "Consolas"
UI_FONT = '"Segoe UI", "Helvetica Neue", Arial, sans-serif'
_ASSETS = resource_path("assets")


def load_fonts() -> tuple[str, str]:
    """Register bundled fonts. Call once after QApplication exists."""
    global GAME_FONT, UI_FONT
    from PySide6.QtGui import QFontDatabase

    game = QFontDatabase.addApplicationFont(str(_ASSETS / "Orbitron.ttf"))
    game_fams = QFontDatabase.applicationFontFamilies(game) if game != -1 else []
    if game_fams:
        GAME_FONT = game_fams[0]

    ui = QFontDatabase.addApplicationFont(str(_ASSETS / "Inter.ttf"))
    ui_fams = QFontDatabase.applicationFontFamilies(ui) if ui != -1 else []
    if ui_fams:
        UI_FONT = f'"{ui_fams[0]}", "Segoe UI", "Helvetica Neue", Arial, sans-serif'
    return GAME_FONT, UI_FONT

# ---- palette --------------------------------------------------------------
BG = "#05070e"          # deep space
BG2 = "#0a0f1e"
PANEL = "#0c1324"       # panels / cards
PANEL2 = "#111a30"      # inputs
LINE = "#1e2b48"        # hairlines
LINE_HI = "#2b3d63"
TEXT = "#e6f3ff"
MUTED = "#7c8db5"
ACCENT = "#22d3ee"      # neon cyan (primary LED)
ACCENT2 = "#a855f7"     # neon violet
ACCENT_INK = "#031218"
OK = "#34d399"          # green LED
DANGER = "#fb7185"      # red LED
WARN = "#fbbf24"        # amber LED

# Per-category chip colors: (background rgba, text color, border rgba).
CATEGORY_COLORS = {
    "room":         ("rgba(34,211,238,0.14)",  "#67e8f9", "rgba(34,211,238,0.55)"),
    "breakfast":    ("rgba(251,191,36,0.14)",  "#fcd34d", "rgba(251,191,36,0.55)"),
    "housekeeping": ("rgba(52,211,153,0.14)",  "#6ee7b7", "rgba(52,211,153,0.55)"),
    "laundry":      ("rgba(168,85,247,0.16)",  "#d8b4fe", "rgba(168,85,247,0.6)"),
    "front lobby":  ("rgba(244,114,182,0.14)", "#f9a8d4", "rgba(244,114,182,0.55)"),
}
_DEFAULT_CHIP = ("rgba(124,141,181,0.16)", "#c7d2fe", "rgba(124,141,181,0.5)")


def chip_style(category: str) -> str:
    bg, fg, border = CATEGORY_COLORS.get(category, _DEFAULT_CHIP)
    return (
        f"background:{bg}; color:{fg}; border:1px solid {border};"
        f"border-radius:9px; padding:2px 9px; font-size:11px; font-weight:600;"
        f"margin-right:3px; letter-spacing:0.4px;"
    )


def qss() -> str:
    """Build the app stylesheet using the resolved UI font (call after load_fonts)."""
    return f"""
QWidget {{
    background: {BG}; color: {TEXT};
    font-family: {UI_FONT};
    font-size: 14px;
}}
QMainWindow {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 {BG}, stop:1 {BG2});
}}
QDialog {{ background: {BG2}; }}

/* ---- Tabs: bigger, neon underline ---- */
QTabWidget::pane {{
    border: 1px solid {LINE}; border-radius: 12px; background: {BG}; top: -1px;
}}
QTabBar::tab {{
    background: {PANEL}; color: {MUTED};
    padding: 15px 30px; margin-right: 3px;
    border: 1px solid {LINE}; border-bottom: 2px solid transparent;
    border-top-left-radius: 10px; border-top-right-radius: 10px;
    font-size: 15px; font-weight: 700; letter-spacing: 1.2px;
    text-transform: uppercase; min-width: 84px;
}}
QTabBar::tab:selected {{
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
        stop:0 rgba(34,211,238,0.10), stop:1 rgba(34,211,238,0.02));
}}
QTabBar::tab:hover {{ color: {TEXT}; }}

QGroupBox {{
    border: 1px solid {LINE}; border-radius: 12px; margin-top: 18px;
    padding: 16px; background: {PANEL};
}}
QGroupBox::title {{
    subcontrol-origin: margin; left: 14px; padding: 0 6px;
    color: {ACCENT}; font-weight: 700; letter-spacing: 1px;
}}

QLineEdit, QComboBox, QDoubleSpinBox, QSpinBox, QListWidget, QTextEdit {{
    background: {PANEL2}; border: 1px solid {LINE}; border-radius: 9px;
    padding: 8px 10px; color: {TEXT};
    selection-background-color: {ACCENT}; selection-color: {ACCENT_INK};
}}
QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus, QSpinBox:focus,
QListWidget:focus {{
    border: 1px solid {ACCENT};
}}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{
    background: {PANEL2}; color: {TEXT}; border: 1px solid {LINE_HI};
    selection-background-color: {ACCENT}; selection-color: {ACCENT_INK};
    outline: none;
}}
QComboBox:disabled, QLineEdit:disabled {{ color: {MUTED}; }}

QPushButton {{
    background: rgba(34,211,238,0.12);
    color: #a5f3fc; border: 1px solid rgba(34,211,238,0.75);
    border-radius: 9px; padding: 9px 18px; font-weight: 700; letter-spacing: 0.8px;
}}
QPushButton:hover {{
    background: rgba(34,211,238,0.26); color: #ecfeff; border-color: {ACCENT};
}}
QPushButton:pressed {{ background: rgba(34,211,238,0.38); }}
QPushButton:disabled {{
    background: rgba(124,141,181,0.08); color: {MUTED}; border-color: {LINE};
}}
QPushButton#ghost {{
    background: rgba(124,141,181,0.10); color: {TEXT};
    border: 1px solid {LINE_HI}; font-weight: 600;
}}
QPushButton#ghost:hover {{ background: rgba(124,141,181,0.22); border-color: {ACCENT}; }}
QPushButton#danger {{
    background: rgba(251,113,133,0.14); color: #fecdd3;
    border: 1px solid rgba(251,113,133,0.75); font-weight: 700;
}}
QPushButton#danger:hover {{ background: rgba(251,113,133,0.28); color: #fff1f2; }}

QTableWidget {{
    background: {PANEL}; gridline-color: transparent;
    border: 1px solid {LINE}; border-radius: 12px;
}}
QTableWidget::item {{ padding: 5px 6px; border-bottom: 1px solid {LINE}; }}
QTableWidget::item:selected {{ background: rgba(34,211,238,0.08); color: {TEXT}; }}
QHeaderView::section {{
    background: {PANEL2}; color: {ACCENT}; padding: 10px 10px;
    border: none; border-bottom: 1px solid {LINE_HI};
    font-size: 11px; font-weight: 700; letter-spacing: 1.2px;
}}

QCheckBox {{ color: {MUTED}; spacing: 6px; }}
QCheckBox::indicator {{
    width: 16px; height: 16px; border: 1px solid {LINE_HI};
    border-radius: 4px; background: {PANEL2};
}}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; }}

QLabel {{ background: transparent; }}
QStatusBar {{
    background: {PANEL}; color: {MUTED}; border-top: 1px solid {LINE};
    font-size: 12px; letter-spacing: 0.5px;
}}
QStatusBar::item {{ border: none; }}
QMenuBar {{ background: {PANEL}; color: {TEXT}; border-bottom: 1px solid {LINE}; }}
QMenuBar::item {{ padding: 6px 12px; }}
QMenuBar::item:selected {{ background: {PANEL2}; color: {ACCENT}; }}
QMenu {{ background: {PANEL}; color: {TEXT}; border: 1px solid {LINE_HI}; }}
QMenu::item {{ padding: 7px 22px; }}
QMenu::item:selected {{ background: {PANEL2}; color: {ACCENT}; }}

QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
QScrollBar::handle:vertical {{
    background: {LINE_HI}; border-radius: 5px; min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {ACCENT}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

/* ---- header bar ---- */
QLabel#appTitle {{
    color: {ACCENT}; font-size: 20px; font-weight: 800; letter-spacing: 3px;
}}
QLabel#badge {{
    color: {ACCENT2}; font-size: 11px; font-weight: 700; letter-spacing: 2px;
    border: 1px solid rgba(168,85,247,0.5); border-radius: 10px; padding: 3px 10px;
    background: rgba(168,85,247,0.10);
}}
QLabel#ledText {{ color: {OK}; font-size: 11px; font-weight: 700; letter-spacing: 2px; }}
"""
