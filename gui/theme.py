"""Shared design tokens + the global QSS stylesheet.

One palette, two fonts, five spacing levels, four radii. Every widget imports
from here — do not hard-code a colour or radius anywhere else in ``gui/``.

The palette is deliberately low-saturation: a warm cream surface, a single
lavender accent, and three tiers of ink for text. The pet sits quietly on the
desktop next to whatever the user is actually working on; nothing here should
compete with their real windows.

Also exposes ``apply_light_palette(app)`` which pins the app to Fusion style
with a forced light QPalette. That matters on Windows 11: with system dark
mode on, Qt would otherwise start from a dark system palette, and the chrome
(title bars, menu frames, message-box bodies) stays dark *even under our QSS*
because palette > stylesheet for those paths. Calling the helper once before
``setStyleSheet`` guarantees every widget starts from a light base.
"""
from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

# --- Palette ----------------------------------------------------------------
# 2026-04-22 revision: the original cream SURFACE read as "dim / too dark" on
# some displays, especially next to pure-white Win11 chrome. Dialogs now sit
# on pure white with warm accents — the contrast against dark text (INK) is
# unambiguous regardless of monitor calibration or system dark mode state.
INK = "#1e1a2e"            # primary text — deep indigo, a touch darker for WCAG AAA
INK_MUTED = "#413a58"       # secondary text — bumped darker so hints stay readable
INK_SUBTLE = "#6a6380"      # tertiary — was #7c748f; still readable on white

SURFACE = "#ffffff"         # dialog background — pure white (was warm cream)
SURFACE_ALT = "#f3f1f7"     # slightly recessed blocks / disabled inputs / code blocks
SURFACE_INPUT = "#ffffff"   # input fields — pure white, border separates them
BORDER = "#d8d4e0"          # default border — cool lavender-gray for crisp edges on white
BORDER_STRONG = "#a9a3bc"   # focused / emphasised border

ACCENT = "#7c6cdb"
ACCENT_STRONG = "#5b48c7"
ACCENT_SOFT = "#eee8fb"

SUCCESS = "#4f9c5d"
DANGER = "#c94f4f"
WARN = "#c78524"

# Chat message colours
USER_ACCENT = "#3d6bb8"
USER_BG = "#e8eff9"
PET_ACCENT = "#7c6cdb"
PET_BG = "#f1ebfb"
TOOL_FG = "#9a8c73"
TOOL_BG = "#f6f1e8"

# --- Typography -------------------------------------------------------------
FONT_PRIMARY = "'Microsoft YaHei UI', 'SF Pro Text', 'Inter', 'Segoe UI', sans-serif"
FONT_MONO = "'Cascadia Mono', 'JetBrains Mono', 'Consolas', monospace"

SIZE_TINY = 11
SIZE_SMALL = 12
SIZE_BODY = 14
SIZE_LEAD = 15
SIZE_TITLE = 19

# Form-label + section-label weight used across dialogs
WEIGHT_REGULAR = 400
WEIGHT_MEDIUM = 600
WEIGHT_BOLD = 700

# --- Geometry ---------------------------------------------------------------
RADIUS_BUTTON = 8
RADIUS_INPUT = 10
RADIUS_BUBBLE = 12
RADIUS_CARD = 14

SPACE_XS = 4
SPACE_S = 8
SPACE_M = 12
SPACE_L = 16
SPACE_XL = 24

# --- Global application stylesheet ------------------------------------------
APP_QSS = f"""
* {{
    font-family: {FONT_PRIMARY};
}}
QWidget {{
    color: {INK};
    font-size: {SIZE_BODY}px;
}}
QDialog {{
    background: {SURFACE};
}}

/* --- Buttons ---------------------------------------------------------- */
QPushButton {{
    background: {ACCENT};
    color: #ffffff;
    border: none;
    border-radius: {RADIUS_BUTTON}px;
    padding: 9px 20px;
    font-size: {SIZE_BODY}px;
    font-weight: {WEIGHT_MEDIUM};
    min-height: 20px;
}}
QPushButton:hover {{
    background: {ACCENT_STRONG};
}}
QPushButton:pressed {{
    background: {ACCENT_STRONG};
}}
QPushButton:disabled {{
    background: {BORDER};
    color: {INK_SUBTLE};
}}
QDialogButtonBox QPushButton {{
    min-width: 76px;
}}
QPushButton#secondary {{
    background: transparent;
    color: {INK_MUTED};
    border: 1px solid {BORDER_STRONG};
}}
QPushButton#secondary:hover {{
    background: {SURFACE_ALT};
    color: {INK};
}}
QPushButton#ghost {{
    background: transparent;
    color: {ACCENT_STRONG};
    border: none;
    padding: 4px 10px;
}}
QPushButton#ghost:hover {{
    color: {ACCENT};
    background: {ACCENT_SOFT};
}}
QPushButton#danger {{
    background: transparent;
    color: {DANGER};
    border: 1px solid {DANGER};
}}
QPushButton#danger:hover {{
    background: rgba(201, 79, 79, 0.08);
}}

/* --- Line / text inputs ----------------------------------------------- */
QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser {{
    background: {SURFACE_INPUT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_INPUT}px;
    padding: 10px 14px;
    font-size: {SIZE_BODY}px;
    color: {INK};
    selection-background-color: {ACCENT_SOFT};
    selection-color: {INK};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus {{
    /* Stronger focus signal than a 1 px border colour shift: double up the
       border so keyboard navigation is visibly trackable — Fusion's default
       focus ring is invisible on light surfaces. */
    border: 2px solid {ACCENT};
    padding: 9px 13px;
}}
QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover {{
    border-color: {BORDER_STRONG};
}}
QLineEdit:disabled, QPlainTextEdit:disabled {{
    color: {INK_SUBTLE};
    background: {SURFACE_ALT};
}}

/* --- Labels ----------------------------------------------------------- */
QLabel {{
    color: {INK};
    background: transparent;
    font-size: {SIZE_BODY}px;
}}
QLabel#hint {{
    color: {INK_MUTED};
    font-size: {SIZE_SMALL}px;
    line-height: 1.5;
}}
QLabel#section {{
    color: {INK_MUTED};
    font-size: {SIZE_SMALL}px;
    font-weight: {WEIGHT_BOLD};
    letter-spacing: 1.2px;
    text-transform: uppercase;
}}
QLabel#status-ok {{
    color: {SUCCESS};
    font-size: {SIZE_SMALL}px;
    font-weight: {WEIGHT_MEDIUM};
}}
QLabel#status-err {{
    color: {DANGER};
    font-size: {SIZE_SMALL}px;
    font-weight: {WEIGHT_MEDIUM};
}}
QLabel#status-muted {{
    color: {INK_SUBTLE};
    font-size: {SIZE_SMALL}px;
}}
QLabel#inline-note {{
    color: {INK_SUBTLE};
    font-size: {SIZE_SMALL}px;
    font-style: italic;
}}
QLabel#field-label {{
    color: {INK};
    font-size: {SIZE_BODY}px;
    font-weight: {WEIGHT_MEDIUM};
}}

/* --- Checkboxes ------------------------------------------------------- */
QCheckBox {{
    spacing: 8px;
    color: {INK_MUTED};
}}
QCheckBox::indicator {{
    width: 14px;
    height: 14px;
    border: 1.5px solid {BORDER_STRONG};
    border-radius: 4px;
    background: {SURFACE_INPUT};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
    image: none;
}}
QCheckBox::indicator:hover {{
    border-color: {ACCENT};
}}

/* --- Menus ------------------------------------------------------------ */
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_CARD}px;
    padding: 6px;
    color: {INK};
}}
QMenu::item {{
    background: transparent;
    padding: 10px 22px 10px 16px;
    margin: 1px 0;
    border-radius: 6px;
    min-width: 200px;
    font-size: {SIZE_BODY}px;
}}
QMenu::item:selected {{
    background: {ACCENT_SOFT};
    color: {ACCENT_STRONG};
}}
QMenu::item:disabled {{
    color: {INK_SUBTLE};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 6px 10px;
}}

/* --- Scrollbars ------------------------------------------------------- */
QScrollBar:vertical {{
    width: 10px;
    background: transparent;
    margin: 4px 0;
    border: none;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_STRONG};
    border-radius: 5px;
    min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{
    background: {INK_SUBTLE};
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
    background: transparent;
}}
QScrollBar:horizontal {{
    height: 10px;
    background: transparent;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_STRONG};
    border-radius: 5px;
    min-width: 24px;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0;
    background: transparent;
}}

/* --- Frames as section cards ----------------------------------------- */
QFrame#card {{
    background: {SURFACE_INPUT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_CARD}px;
}}
QFrame#divider {{
    background: {BORDER};
    max-height: 1px;
    min-height: 1px;
    border: none;
}}

/* --- List views ------------------------------------------------------- */
QListWidget {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: {RADIUS_INPUT}px;
    padding: 6px;
    outline: 0;  /* kill Qt's dotted focus rectangle; we style selection ourselves */
}}
QListWidget::item {{
    background: transparent;
    border-radius: 8px;
    padding: 8px 12px;
    margin: 2px 0;
    color: {INK};
}}
QListWidget::item:hover {{
    background: {SURFACE_ALT};
}}
QListWidget::item:selected {{
    background: {ACCENT_SOFT};
    color: {INK};
    /* Accent rail on the left edge signals selection with a content-free
       border rather than tinting the whole row more strongly. */
    border-left: 3px solid {ACCENT};
    padding-left: 9px;  /* compensate for 3 px border so text doesn't shift */
}}
QListWidget::item:selected:!active {{
    /* Keep selection visible when focus moves to a button. */
    background: {ACCENT_SOFT};
    color: {INK};
}}

/* --- Tab widget (unified settings) ----------------------------------- */
QTabWidget::pane {{
    border: none;
    background: {SURFACE};
}}
QTabBar {{
    background: transparent;
    qproperty-drawBase: 0;
}}
QTabBar::tab {{
    background: transparent;
    color: {INK_MUTED};
    padding: 10px 18px;
    margin: 0 2px;
    border: none;
    border-radius: 8px 8px 0 0;
    font-weight: {WEIGHT_MEDIUM};
}}
QTabBar::tab:hover {{
    color: {INK};
    background: {SURFACE_ALT};
}}
QTabBar::tab:selected {{
    color: {ACCENT_STRONG};
    border-bottom: 2px solid {ACCENT};
}}
"""


def apply_light_palette(app) -> None:
    """Pin the QApplication to Fusion + a forced light palette.

    Call once at startup, *before* ``app.setStyleSheet(APP_QSS)``. QSS only
    covers widgets it explicitly targets; palette covers everything else
    (native dialogs, tooltips, menu frames painted by Qt's style code, etc.).
    On Windows with system dark mode, skipping this leaves those paths dark.
    """
    app.setStyle("Fusion")

    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(SURFACE))
    pal.setColor(QPalette.WindowText, QColor(INK))
    pal.setColor(QPalette.Base, QColor(SURFACE_INPUT))
    pal.setColor(QPalette.AlternateBase, QColor(SURFACE_ALT))
    pal.setColor(QPalette.Text, QColor(INK))
    pal.setColor(QPalette.PlaceholderText, QColor(INK_SUBTLE))
    pal.setColor(QPalette.Button, QColor(SURFACE))
    pal.setColor(QPalette.ButtonText, QColor(INK))
    pal.setColor(QPalette.BrightText, QColor("#ffffff"))
    pal.setColor(QPalette.Highlight, QColor(ACCENT))
    pal.setColor(QPalette.HighlightedText, QColor("#ffffff"))
    pal.setColor(QPalette.ToolTipBase, QColor(SURFACE))
    pal.setColor(QPalette.ToolTipText, QColor(INK))
    pal.setColor(QPalette.Link, QColor(ACCENT_STRONG))
    pal.setColor(QPalette.LinkVisited, QColor(ACCENT))
    pal.setColor(QPalette.Light, QColor(SURFACE))
    pal.setColor(QPalette.Midlight, QColor(SURFACE_ALT))
    pal.setColor(QPalette.Mid, QColor(BORDER))
    pal.setColor(QPalette.Dark, QColor(BORDER_STRONG))
    pal.setColor(QPalette.Shadow, QColor(INK_MUTED))

    # Disabled variants — greyed-out controls still need to be readable
    pal.setColor(QPalette.Disabled, QPalette.Text, QColor(INK_SUBTLE))
    pal.setColor(QPalette.Disabled, QPalette.WindowText, QColor(INK_SUBTLE))
    pal.setColor(QPalette.Disabled, QPalette.ButtonText, QColor(INK_SUBTLE))

    app.setPalette(pal)

