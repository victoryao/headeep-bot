"""
Shared theme constants and QSS stylesheets for headeep-bot GUI.
Colors match the existing web UI theme.
"""

# ── Color palette ──────────────────────────────────────
PRIMARY = "#3B6DE2"
PRIMARY_HOVER = "#2D5BD0"
PRIMARY_LIGHT = "#EBF1FD"
TEXT_DARK = "#2C3A5C"
TEXT_SECONDARY = "#6B7A99"
TEXT_LIGHT = "#9AA5BE"
BORDER = "#E8EDF3"
BG_MAIN = "#F5F7FB"
BG_CARD = "#FFFFFF"
BG_SIDEBAR = "#FFFFFF"
SUCCESS = "#22C55E"
DANGER = "#EF4444"
WARNING = "#F59E0B"

# ── Reusable QSS ──────────────────────────────────────

SIDEBAR_STYLE = f"""
    QFrame#sidebar {{
        background: {BG_SIDEBAR};
        border-right: 1px solid {BORDER};
    }}
    QLabel#logo {{
        font-size: 18px;
        font-weight: bold;
        color: {PRIMARY};
        padding: 18px 12px 6px 12px;
    }}
    QLabel#subtitle {{
        font-size: 11px;
        color: {TEXT_LIGHT};
        padding: 0 12px 12px 12px;
    }}
"""

NAV_BUTTON_STYLE = f"""
    QPushButton {{
        background: transparent;
        color: {TEXT_SECONDARY};
        border: none;
        text-align: left;
        padding: 10px 16px;
        font-size: 13px;
        border-radius: 6px;
        margin: 2px 8px;
    }}
    QPushButton:hover {{
        background: {PRIMARY_LIGHT};
        color: {PRIMARY};
    }}
    QPushButton:checked {{
        background: {PRIMARY_LIGHT};
        color: {PRIMARY};
        font-weight: bold;
    }}
"""

STATUS_STYLE = f"""
    QLabel#status {{
        font-size: 11px;
        color: {TEXT_LIGHT};
        padding: 8px 12px;
    }}
"""

PRIMARY_BUTTON = f"""
    QPushButton {{
        background: {PRIMARY};
        color: white;
        border: none;
        padding: 8px 20px;
        border-radius: 6px;
        font-size: 13px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background: {PRIMARY_HOVER};
    }}
    QPushButton:pressed {{
        background: #244DB8;
    }}
    QPushButton:disabled {{
        background: #B0C4F0;
    }}
"""

DANGER_BUTTON = f"""
    QPushButton {{
        background: white;
        color: {DANGER};
        border: 1px solid {DANGER};
        padding: 5px 14px;
        border-radius: 5px;
        font-size: 12px;
    }}
    QPushButton:hover {{
        background: {DANGER};
        color: white;
    }}
"""

GHOST_BUTTON = f"""
    QPushButton {{
        background: transparent;
        color: {TEXT_SECONDARY};
        border: 1px solid {BORDER};
        padding: 5px 14px;
        border-radius: 5px;
        font-size: 12px;
    }}
    QPushButton:hover {{
        background: {BG_MAIN};
        color: {TEXT_DARK};
    }}
"""

SUCCESS_BUTTON = f"""
    QPushButton {{
        background: {SUCCESS};
        color: white;
        border: none;
        padding: 5px 14px;
        border-radius: 5px;
        font-size: 12px;
    }}
    QPushButton:hover {{
        background: #16A34A;
    }}
"""

CARD_STYLE = f"""
    QFrame#taskCard {{
        background: {BG_CARD};
        border: 1px solid {BORDER};
        border-radius: 10px;
        padding: 14px;
    }}
    QFrame#taskCard:hover {{
        border: 1px solid {PRIMARY};
    }}
"""

TAB_STYLE = f"""
    QPushButton {{
        background: transparent;
        color: {TEXT_SECONDARY};
        border: none;
        border-bottom: 2px solid transparent;
        padding: 8px 18px;
        font-size: 13px;
    }}
    QPushButton:hover {{
        color: {PRIMARY};
    }}
    QPushButton:checked {{
        color: {PRIMARY};
        border-bottom: 2px solid {PRIMARY};
        font-weight: bold;
    }}
"""

INPUT_STYLE = f"""
    QLineEdit, QTextEdit {{
        border: 1px solid {BORDER};
        border-radius: 6px;
        padding: 8px 12px;
        font-size: 13px;
        color: {TEXT_DARK};
        background: {BG_CARD};
    }}
    QLineEdit:focus, QTextEdit:focus {{
        border: 1px solid {PRIMARY};
    }}
"""

LABEL_STYLE = f"""
    QLabel {{
        color: {TEXT_DARK};
        font-size: 13px;
        font-weight: bold;
    }}
"""

CHECKBOX_STYLE = f"""
    QCheckBox {{
        color: {TEXT_DARK};
        font-size: 13px;
        spacing: 8px;
    }}
    QCheckBox::indicator {{
        width: 18px;
        height: 18px;
        border-radius: 4px;
        border: 2px solid {BORDER};
    }}
    QCheckBox::indicator:checked {{
        background: {PRIMARY};
        border: 2px solid {PRIMARY};
    }}
"""

SCROLL_AREA_STYLE = f"""
    QScrollArea {{
        border: none;
        background: {BG_MAIN};
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 8px;
        margin: 0;
    }}
    QScrollBar::handle:vertical {{
        background: {BORDER};
        border-radius: 4px;
        min-height: 30px;
    }}
    QScrollBar::handle:vertical:hover {{
        background: {TEXT_LIGHT};
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0px;
    }}
"""

# ── Toggle switch (big button-style) ──────────────────
TOGGLE_ON_STYLE = f"""
    QPushButton {{
        background: {SUCCESS};
        color: white;
        border: none;
        padding: 10px 16px;
        border-radius: 8px;
        font-size: 13px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background: #16A34A;
    }}
"""

TOGGLE_OFF_STYLE = f"""
    QPushButton {{
        background: {BORDER};
        color: {TEXT_SECONDARY};
        border: none;
        padding: 10px 16px;
        border-radius: 8px;
        font-size: 13px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background: #D0D8E8;
    }}
"""
