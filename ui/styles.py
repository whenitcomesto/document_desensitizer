"""
Application stylesheet — Purple / Indigo tech style.
Supports light and dark themes.
"""
import os as _os
from typing import Tuple

# ── Light palette ──────────────────────────────────────────────────────────────
LIGHT_PALETTE: dict = {
    # Backgrounds
    "bg_app":         "#F4F6F9",   # neutral SaaS gray
    "bg_surface":     "#FFFFFF",
    "bg_raised":      "#F1F5F9",   # cool gray (was purple #EDE9FE)
    "bg_hover":       "#E2E8F0",   # cool gray (was purple #DDD6FE)
    "bg_selected":    "#F1F5F9",   # cool gray (was purple #EDE9FE)
    # Accent — indigo-purple (kept for primary CTA buttons only)
    "accent":         "#6366F1",
    "accent_light":   "#EEF2FF",
    "accent_hover":   "#4F46E5",
    "accent_pressed": "#4338CA",
    # Preset/data badges
    "blue":           "#818CF8",
    "blue_light":     "#F1F5F9",   # neutral (was purple-tinted #EEF2FF)
    "green":          "#10B981",
    "green_light":    "#D1FAE5",
    # Status
    "success":        "#10B981",
    "success_bg":     "#D1FAE5",
    "warning":        "#F59E0B",
    "warning_bg":     "#FEF3C7",
    "error":          "#EF4444",
    "error_bg":       "#FEE2E2",
    # Text
    "text_primary":   "#1E293B",   # dark slate (was dark purple #1E1B4B)
    "text_secondary": "#6B7280",
    "text_muted":     "#9CA3AF",
    "text_disabled":  "#D1D5DB",
    # Borders
    "border":         "#E2E8F0",   # neutral gray (was purple-tinted #E9E7FF)
    "border_strong":  "#CBD5E1",   # slate gray (was purple #C4B5FD)
    "border_focus":   "#64748B",   # slate (was accent purple #6366F1)
    # Interactive controls (checkboxes, radios when checked)
    "control_checked": "#374151",  # dark slate
    # Side nav (always dark — same in both themes to stay visually distinct)
    "topbar_bg":      "#1E293B",   # dark slate nav
    "nav_active_bg":  "#334155",   # slate active
}

# ── Dark palette ───────────────────────────────────────────────────────────────
DARK_PALETTE: dict = {
    # Backgrounds
    "bg_app":         "#0F172A",   # dark slate (was dark purple #15122A)
    "bg_surface":     "#1E293B",   # slate surface (was #1F1A36)
    "bg_raised":      "#1E293B",   # dark slate (was purple #2A2448)
    "bg_hover":       "#334155",   # slate (was purple #342E5C)
    "bg_selected":    "#263347",   # slate (was purple #2E2852)
    # Accent — indigo-purple (kept for primary CTA buttons only)
    "accent":         "#818CF8",
    "accent_light":   "#1E293B",   # neutral (was purple #2A2448)
    "accent_hover":   "#6366F1",
    "accent_pressed": "#4F46E5",
    # Preset/data badges
    "blue":           "#818CF8",
    "blue_light":     "#263347",   # neutral (was purple #2A2448)
    "green":          "#34D399",
    "green_light":    "#064E3B",
    # Status
    "success":        "#34D399",
    "success_bg":     "#064E3B",
    "warning":        "#FBBF24",
    "warning_bg":     "#451A03",
    "error":          "#F87171",
    "error_bg":       "#450A0A",
    # Text
    "text_primary":   "#F1F5F9",   # neutral light (was purple-tinted #F5F3FF)
    "text_secondary": "#94A3B8",   # slate (was #9CA3AF)
    "text_muted":     "#64748B",   # slate (was #6B7280)
    "text_disabled":  "#334155",   # slate (was #374151)
    # Borders
    "border":         "#334155",   # slate (was purple #2E2852)
    "border_strong":  "#475569",   # slate (was purple #4C4580)
    "border_focus":   "#94A3B8",   # slate (was accent purple #818CF8)
    # Interactive controls (checkboxes, radios when checked)
    "control_checked": "#94A3B8",  # slate
    # Side nav (darker in dark mode)
    "topbar_bg":      "#0F172A",   # darkest slate
    "nav_active_bg":  "#1E293B",   # slate active
}

# ── Mutable active palette (starts as light) ──────────────────────────────────
PALETTE: dict = dict(LIGHT_PALETTE)
_is_dark: bool = False

# ── Entity highlight colours ───────────────────────────────────────────────────
# Each entry: {"light": (bg_hex, fg_hex), "dark": (bg_hex, fg_hex)}
ENTITY_COLORS: dict = {
    "person":        {"light": ("#BFDBFE", "#1D4ED8"), "dark": ("#1E3A5F", "#93C5FD")},
    "organization":  {"light": ("#FED7AA", "#C2410C"), "dark": ("#4A1D00", "#FB923C")},
    "address":       {"light": ("#BBF7D0", "#15803D"), "dark": ("#052E16", "#6EE7B7")},
    "email":         {"light": ("#E9D5FF", "#7C3AED"), "dark": ("#3B1668", "#C4B5FD")},
    "phone":         {"light": ("#A5F3FC", "#0E7490"), "dark": ("#083344", "#67E8F9")},
    "chinese_id":    {"light": ("#FECACA", "#DC2626"), "dark": ("#450A0A", "#FCA5A5")},
    "passport":      {"light": ("#FBCFE8", "#BE185D"), "dark": ("#500724", "#F9A8D4")},
    "bank_card":     {"light": ("#FDE68A", "#D97706"), "dark": ("#451A03", "#FCD34D")},
    "social_credit": {"light": ("#CCFBF1", "#0F766E"), "dark": ("#042F2E", "#5EEAD4")},
    "url":           {"light": ("#C7D2FE", "#4338CA"), "dark": ("#1E1A4B", "#A5B4FC")},
    "custom":        {"light": ("#E5E7EB", "#374151"), "dark": ("#1F2937", "#9CA3AF")},
}


def get_entity_color(type_str: str) -> Tuple[str, str]:
    """Return (background_hex, foreground_hex) for the given entity type string."""
    mode = "dark" if _is_dark else "light"
    entry = ENTITY_COLORS.get(type_str, ENTITY_COLORS["custom"])
    return entry[mode]


def is_dark_theme() -> bool:
    """Return True if currently in dark mode."""
    return _is_dark


def toggle_theme() -> bool:
    """Toggle light/dark theme, updating mutable PALETTE. Returns True if now dark."""
    global _is_dark
    _is_dark = not _is_dark
    PALETTE.clear()
    PALETTE.update(DARK_PALETTE if _is_dark else LIGHT_PALETTE)
    return _is_dark


# ── Arrow icon for QComboBox ──────────────────────────────────────────────────
_ICON_DIR  = _os.path.dirname(_os.path.abspath(__file__))
_ICONS_DIR = _os.path.join(_ICON_DIR, "icons")
_ARROW_SVG = _os.path.join(_ICONS_DIR, "arrow_down.svg").replace("\\", "/")

# ── Stylesheet template ────────────────────────────────────────────────────────
_QSS_TEMPLATE = """
/* ── Global ─────────────────────────────────────────────────────────── */
* {
    font-family: "SF Pro Display", "SF Pro Text", "Segoe UI", "PingFang SC",
                 "Microsoft YaHei UI", "Helvetica Neue", Arial, sans-serif;
    font-size: 14px;
    color: %(text_primary)s;
}
QMainWindow, QDialog { background-color: %(bg_app)s; }
QWidget { background-color: transparent; }

/* ── Tabs ───────────────────────────────────────────────────────────── */
QTabWidget::pane {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 14px;
    margin-top: -1px;
}
QTabWidget { background-color: %(bg_app)s; }
QTabBar { background: transparent; }
QTabBar::tab {
    background: transparent;
    color: %(text_secondary)s;
    padding: 11px 22px;
    border: none;
    border-bottom: 2px solid transparent;
    margin-right: 2px;
    font-size: 14px;
    font-weight: 500;
}
QTabBar::tab:selected {
    color: %(text_primary)s;
    border-bottom: 2px solid %(text_primary)s;
    font-weight: 600;
}
QTabBar::tab:hover:!selected {
    color: %(text_primary)s;
    background-color: %(bg_raised)s;
    border-radius: 6px 6px 0 0;
}

/* ── Buttons: Default (secondary / outline) ─────────────────────────── */
QPushButton {
    background-color: %(bg_surface)s;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 10px;
    padding: 7px 16px;
    font-size: 14px;
    font-weight: 500;
    min-height: 36px;
}
QPushButton:hover   { background-color: %(bg_raised)s; color: %(text_primary)s; border-color: %(border_focus)s; }
QPushButton:pressed { background-color: %(bg_hover)s; }
QPushButton:disabled { background-color: %(bg_raised)s; color: %(text_disabled)s; border-color: %(border)s; }

QPushButton#secondary {
    background-color: %(bg_surface)s;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    min-height: 36px;
}
QPushButton#secondary:hover   { background-color: %(bg_raised)s; color: %(text_primary)s; border-color: %(border_focus)s; }
QPushButton#secondary:pressed { background-color: %(bg_hover)s; }
QPushButton#secondary:disabled { color: %(text_disabled)s; border-color: %(border)s; }

QPushButton#danger {
    background-color: %(bg_surface)s;
    color: %(error)s;
    border: 1.5px solid %(border_strong)s;
    min-height: 36px;
}
QPushButton#danger:hover { background-color: %(error_bg)s; border-color: %(error)s; }

QPushButton#ghost {
    background: transparent;
    color: %(text_secondary)s;
    border: none;
    padding: 6px 12px;
    min-height: 36px;
}
QPushButton#ghost:hover { color: %(text_primary)s; background-color: %(bg_raised)s; border-radius: 6px; }

/* CTA — Start desensitization */
QPushButton#start_btn {
    background-color: %(accent)s;
    color: #FFFFFF;
    border: none;
    font-size: 14px;
    font-weight: 700;
    padding: 11px 28px;
    border-radius: 8px;
    min-height: 44px;
}
QPushButton#start_btn:hover   { background-color: %(accent_hover)s; }
QPushButton#start_btn:pressed { background-color: %(accent_pressed)s; }
QPushButton#start_btn:disabled { background-color: %(text_disabled)s; color: #FFFFFF; border: none; }

/* Save button */
QPushButton#save_btn {
    background-color: %(accent)s;
    color: #FFFFFF;
    border: none;
    font-size: 14px;
    font-weight: 600;
    padding: 7px 22px;
    border-radius: 7px;
    min-height: 36px;
}
QPushButton#save_btn:hover   { background-color: %(accent_hover)s; }
QPushButton#save_btn:pressed { background-color: %(accent_pressed)s; }

/* Review mode trigger */
QPushButton#review_btn {
    background-color: %(bg_surface)s;
    color: %(text_primary)s;
    border: 1.5px solid %(border_strong)s;
    font-size: 14px;
    font-weight: 600;
    padding: 10px 20px;
    border-radius: 10px;
    min-height: 44px;
}
QPushButton#review_btn:hover   { background-color: %(bg_raised)s; border-color: %(border_focus)s; }
QPushButton#review_btn:disabled { background-color: %(bg_raised)s; color: %(text_disabled)s; border-color: %(border)s; }

/* Apply / confirm inside review panel */
QPushButton#apply_btn {
    background-color: %(success)s;
    color: #FFFFFF;
    border: none;
    font-size: 14px;
    font-weight: 700;
    padding: 10px 24px;
    border-radius: 8px;
    min-height: 44px;
}
QPushButton#apply_btn:hover   { background-color: #059669; }
QPushButton#apply_btn:disabled { background-color: %(text_disabled)s; color: #FFFFFF; }

/* Submit per-file */
QPushButton#submit_btn {
    background-color: %(accent)s;
    color: #FFFFFF;
    border: none;
    font-size: 14px;
    font-weight: 700;
    padding: 9px 22px;
    border-radius: 8px;
    min-height: 44px;
}
QPushButton#submit_btn:hover   { background-color: %(accent_hover)s; }
QPushButton#submit_btn:pressed { background-color: %(accent_pressed)s; }
QPushButton#submit_btn:disabled { background-color: %(text_disabled)s; color: #FFFFFF; border: none; }

/* Cancel / Back */
QPushButton#cancel_btn {
    background-color: transparent;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    padding: 10px 18px;
    font-size: 14px;
    border-radius: 10px;
    min-height: 44px;
}
QPushButton#cancel_btn:hover { background-color: %(bg_raised)s; color: %(text_primary)s; }

/* Compact nav arrow buttons */
QPushButton#nav_btn {
    background-color: %(bg_surface)s;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 6px;
    padding: 4px 8px;
    font-size: 14px;
    min-height: 30px;
    min-width: 30px;
}
QPushButton#nav_btn:hover   { background-color: %(bg_raised)s; color: %(text_primary)s; }
QPushButton#nav_btn:disabled { color: %(text_disabled)s; border-color: %(border)s; }

/* Inline keep toggle on entity list item */
QPushButton#keep_item_btn {
    background-color: transparent;
    color: %(text_muted)s;
    border: 1px solid %(border)s;
    border-radius: 5px;
    font-size: 13px;
    padding: 2px 5px;
    min-height: 24px;
    min-width: 24px;
    max-width: 28px;
    max-height: 28px;
}
QPushButton#keep_item_btn:hover   { background-color: %(warning_bg)s; border-color: %(warning)s; color: %(warning)s; }
QPushButton#keep_item_btn:checked { background-color: %(warning_bg)s; border-color: %(warning)s; color: %(warning)s; }

/* Preset name cards */
QPushButton#preset_btn {
    background-color: %(bg_raised)s;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 500;
    min-width: 88px;
    min-height: 36px;
}
QPushButton#preset_btn:hover  { background-color: %(bg_hover)s; border-color: %(border_focus)s; color: %(text_primary)s; }
QPushButton#preset_btn:checked {
    background-color: %(control_checked)s;
    border-color: %(control_checked)s;
    color: #FFFFFF;
    font-weight: 700;
}
QPushButton#preset_btn:disabled { background: %(bg_raised)s; color: %(text_muted)s; border-color: %(border)s; }

/* "Shared" preset */
QPushButton#preset_btn_shared {
    background-color: %(bg_raised)s;
    color: %(text_secondary)s;
    border: 1.5px dashed %(border_focus)s;
    border-radius: 10px;
    padding: 7px 14px;
    font-size: 13px;
    font-weight: 500;
    min-width: 88px;
    min-height: 36px;
}
QPushButton#preset_btn_shared:hover  { background-color: %(bg_hover)s; color: %(text_primary)s; }
QPushButton#preset_btn_shared:checked {
    background-color: %(control_checked)s;
    border-color: %(control_checked)s;
    color: #FFFFFF;
    font-weight: 700;
}

/* Keep-original toggle */
QPushButton#keep_btn {
    background-color: %(bg_surface)s;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 7px;
    padding: 7px 16px;
    font-size: 14px;
    min-height: 36px;
}
QPushButton#keep_btn:hover   { background-color: %(warning_bg)s; border-color: %(warning)s; color: %(warning)s; }
QPushButton#keep_btn:checked { background-color: %(warning_bg)s; border-color: %(warning)s; color: %(warning)s; font-weight: 600; }

/* Keep-all-remaining */
QPushButton#keep_remaining_btn {
    background-color: %(bg_surface)s;
    color: %(text_secondary)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 7px;
    padding: 9px 14px;
    font-size: 13px;
    min-height: 44px;
}
QPushButton#keep_remaining_btn:hover { background-color: %(warning_bg)s; border-color: %(warning)s; color: %(warning)s; }

/* Clear/Undo decision */
QPushButton#clear_btn {
    background: transparent;
    color: %(error)s;
    border: 1px solid transparent;
    padding: 7px 12px;
    font-size: 13px;
    min-height: 36px;
    border-radius: 5px;
}
QPushButton#clear_btn:hover { background-color: %(error_bg)s; border-color: %(error)s; }

/* ── Inputs ─────────────────────────────────────────────────────────── */
QLineEdit, QTextEdit, QPlainTextEdit {
    background-color: %(bg_surface)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 10px;
    padding: 7px 11px;
    font-size: 14px;
    selection-background-color: %(bg_selected)s;
    selection-color: %(text_primary)s;
    min-height: 36px;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus { border-color: %(border_focus)s; }
QLineEdit:disabled { background-color: %(bg_raised)s; color: %(text_disabled)s; border-color: %(border)s; }

/* Full-document read-only pane */
QTextEdit#doc_view {
    background-color: %(bg_app)s;
    border: 1px solid %(border)s;
    border-radius: 8px;
    padding: 10px;
    font-size: 13px;
    line-height: 1.6;
    min-height: 36px;
}

/* Occurrence snippets list pane */
QTextEdit#occ_view {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 8px;
    padding: 8px;
    font-size: 13px;
    min-height: 36px;
}

/* ── ComboBox with visible arrow ─────────────────────────────────────── */
QComboBox {
    background-color: %(bg_surface)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 10px;
    padding: 7px 36px 7px 11px;
    font-size: 14px;
    min-width: 120px;
    min-height: 36px;
}
QComboBox:focus { border-color: %(border_focus)s; }
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 30px;
    border: none;
    border-left: 1px solid %(border)s;
    border-radius: 0 9px 9px 0;
    background-color: %(bg_raised)s;
}
QComboBox::drop-down:hover { background-color: %(bg_hover)s; }
QComboBox::down-arrow { image: url(%(arrow_down)s); width: 10px; height: 6px; }
QComboBox QAbstractItemView {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 6px;
    selection-background-color: %(bg_selected)s;
    selection-color: %(text_primary)s;
    font-size: 14px;
    padding: 2px;
}

/* ── SpinBox ─────────────────────────────────────────────────────────── */
QSpinBox {
    background-color: %(bg_surface)s;
    border: 1.5px solid %(border_strong)s;
    border-radius: 7px;
    padding: 5px 8px;
    font-size: 14px;
    min-height: 30px;
}
QSpinBox:focus { border-color: %(border_focus)s; }
QSpinBox::up-button, QSpinBox::down-button { width: 0; border: none; }

/* ── Checkboxes & Radios ─────────────────────────────────────────────── */
QCheckBox { spacing: 8px; min-height: 24px; font-size: 14px; }
QCheckBox::indicator {
    width: 16px; height: 16px;
    border: 1.5px solid %(border_strong)s;
    border-radius: 4px;
    background: %(bg_surface)s;
}
QCheckBox::indicator:hover   { border-color: %(text_secondary)s; }
QCheckBox::indicator:checked { background-color: %(control_checked)s; border-color: %(control_checked)s; }

QRadioButton { spacing: 8px; font-size: 14px; }
QRadioButton::indicator {
    width: 16px; height: 16px;
    border: 1.5px solid %(border_strong)s;
    border-radius: 9px;
    background: %(bg_surface)s;
}
QRadioButton::indicator:checked { background-color: %(control_checked)s; border-color: %(control_checked)s; }

/* ── Tables ─────────────────────────────────────────────────────────── */
QTableWidget, QTableView {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 8px;
    gridline-color: %(border)s;
    alternate-background-color: %(bg_app)s;
    selection-background-color: %(bg_selected)s;
    selection-color: %(text_primary)s;
    font-size: 14px;
    outline: none;
}
QHeaderView { background-color: %(bg_surface)s; }
QHeaderView::section {
    background-color: %(bg_app)s;
    color: %(text_secondary)s;
    padding: 9px 14px;
    border: none;
    border-bottom: 1px solid %(border)s;
    border-right: 1px solid %(border)s;
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
QHeaderView::section:last-section { border-right: none; }
QTableWidget::item, QTableView::item { padding: 7px 14px; min-height: 32px; border: none; }

/* ── List Widget ─────────────────────────────────────────────────────── */
QListWidget {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 8px;
    font-size: 14px;
    outline: none;
    padding: 4px;
}
QListWidget::item { border-radius: 6px; padding: 0px; min-height: 56px; }
QListWidget::item:hover    { background-color: %(bg_raised)s; }
QListWidget::item:selected { background-color: %(bg_selected)s; border-left: 3px solid %(border_focus)s; }

/* Occurrence snippets list */
QListWidget#occ_list {
    background-color: %(bg_app)s;
    border: 1px solid %(border)s;
    border-radius: 8px;
    font-size: 13px;
    outline: none;
    padding: 2px;
}
QListWidget#occ_list::item { min-height: 36px; border-radius: 4px; padding: 4px 8px; }
QListWidget#occ_list::item:hover    { background-color: %(bg_raised)s; }
QListWidget#occ_list::item:selected { background-color: %(bg_selected)s; border-left: 3px solid %(border_focus)s; }

/* ── Group Box ───────────────────────────────────────────────────────── */
QGroupBox {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 14px;
    margin-top: 16px;
    padding: 16px 14px 12px 14px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
    color: %(text_secondary)s;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    background-color: %(bg_app)s;
}

/* ── Progress Bar ────────────────────────────────────────────────────── */
QProgressBar {
    border: none; border-radius: 4px;
    background-color: %(bg_raised)s;
    height: 6px; color: transparent; font-size: 0px;
}
QProgressBar::chunk { background-color: %(accent)s; border-radius: 4px; }

/* ── Scroll Bars ─────────────────────────────────────────────────────── */
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: %(border_strong)s; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: %(text_secondary)s; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QScrollBar:horizontal { background: transparent; height: 8px; }
QScrollBar::handle:horizontal { background: %(border_strong)s; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }

/* ── Frames / Dividers ───────────────────────────────────────────────── */
QFrame#drop_zone   { background-color: %(bg_surface)s; border: 2px dashed %(border_strong)s; border-radius: 12px; }
QFrame#drop_zone:hover { background-color: %(bg_raised)s; border-color: %(border_focus)s; }
QFrame#review_left_panel { background-color: %(bg_app)s; border-right: 1px solid %(border)s; }
QFrame[frameShape="4"], QFrame[frameShape="5"] { color: %(border)s; max-height: 1px; }

/* ── Labels ──────────────────────────────────────────────────────────── */
QLabel                { font-size: 14px; }
QLabel#status_label   { color: %(text_secondary)s; font-size: 13px; }
QLabel#hint           { color: %(text_secondary)s; font-size: 13px; }
QLabel#pane_label     { color: %(text_muted)s; font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; }
QLabel#success_label  { color: %(success)s; font-weight: 600; font-size: 13px; }
QLabel#warning_label  { color: %(warning)s; font-weight: 600; font-size: 13px; }
QLabel#error_label    { color: %(error)s;   font-weight: 600; font-size: 13px; }

QLabel#entity_text    { font-size: 22px; font-weight: 700; color: %(text_primary)s; }
QLabel#entity_meta    { font-size: 13px; color: %(text_secondary)s; }
QLabel#section_title  { font-size: 15px; font-weight: 700; color: %(text_primary)s; }
QLabel#queue_header   { font-size: 12px; font-weight: 700; color: %(text_muted)s;
                        padding: 4px 0; text-transform: uppercase; letter-spacing: 0.5px; }
QLabel#ctx_hint       { color: %(text_muted)s; font-size: 12px; font-style: italic; }

/* ── Misc ────────────────────────────────────────────────────────────── */
QSplitter::handle  { background: %(border)s; width: 1px; height: 1px; }
QToolTip {
    background-color: %(text_primary)s; color: #FFFFFF;
    border: none; border-radius: 5px;
    padding: 6px 10px; font-size: 13px;
}

/* ── Dialogs ─────────────────────────────────────────────────────────── */
QDialog { background-color: %(bg_app)s; }
QMessageBox { background-color: %(bg_app)s; }
QMessageBox QLabel { color: %(text_primary)s; font-size: 14px; }
QInputDialog { background-color: %(bg_app)s; }
QFileDialog { background-color: %(bg_app)s; }

/* ══════════════════════════════════════════════════════════════════════
   SIDE NAVIGATION BAR
   ══════════════════════════════════════════════════════════════════════ */
QFrame#side_nav {
    background-color: %(topbar_bg)s;
    border-right: 1px solid %(border_strong)s;
    min-width: 72px;
    max-width: 72px;
}

/* Large emoji nav buttons */
QPushButton#side_nav_btn {
    background: transparent;
    color: rgba(255, 255, 255, 0.65);
    border: none;
    border-radius: 10px;
    font-size: 22px;
    min-width: 52px;
    min-height: 52px;
    max-width: 52px;
    max-height: 52px;
    padding: 0px;
}
QPushButton#side_nav_btn:hover {
    background-color: rgba(255, 255, 255, 0.12);
    color: rgba(255, 255, 255, 0.95);
}
QPushButton#side_nav_btn:checked {
    background-color: %(nav_active_bg)s;
    color: #FFFFFF;
}

/* Small utility buttons (lang / dark-mode toggle) */
QPushButton#nav_util_btn {
    background: transparent;
    color: rgba(255, 255, 255, 0.45);
    border: none;
    border-radius: 8px;
    font-size: 16px;
    min-width: 44px;
    min-height: 44px;
    max-width: 44px;
    max-height: 44px;
    padding: 0px;
}
QPushButton#nav_util_btn:hover {
    background-color: rgba(255, 255, 255, 0.12);
    color: rgba(255, 255, 255, 0.85);
}

/* ══════════════════════════════════════════════════════════════════════
   REVIEW LAB — ENTITY TREE (left pane)
   ══════════════════════════════════════════════════════════════════════ */
QTreeWidget {
    background-color: %(bg_surface)s;
    border: none;
    outline: none;
    font-size: 13px;
    padding: 2px;
}
QTreeWidget::item {
    padding: 3px 4px;
    min-height: 26px;
    border-radius: 4px;
}
QTreeWidget::item:hover    { background-color: %(bg_raised)s; }
QTreeWidget::item:selected {
    background-color: %(bg_selected)s;
    color: %(text_primary)s;
    border-left: 2px solid %(border_focus)s;
}
QTreeWidget::branch { background: transparent; }

/* ══════════════════════════════════════════════════════════════════════
   REVIEW LAB — CANVAS (middle pane)
   ══════════════════════════════════════════════════════════════════════ */
QTextEdit#canvas_view {
    background-color: %(bg_surface)s;
    border: none;
    border-radius: 0px;
    padding: 20px 24px;
    font-size: 14px;
    line-height: 1.7;
    selection-background-color: %(bg_selected)s;
    min-height: 36px;
}

/* ══════════════════════════════════════════════════════════════════════
   REVIEW LAB — PROPERTY INSPECTOR (right pane)
   ══════════════════════════════════════════════════════════════════════ */
QFrame#inspector_frame {
    background-color: %(bg_app)s;
    border-left: 1px solid %(border)s;
}
QLabel#inspector_entity_text {
    font-size: 17px;
    font-weight: 700;
    color: %(text_primary)s;
}
QLabel#inspector_occ {
    font-size: 12px;
    color: %(text_muted)s;
}
QLabel#inspector_empty {
    font-size: 13px;
    color: %(text_muted)s;
    font-style: italic;
}

/* ══════════════════════════════════════════════════════════════════════
   REVIEW LAB — CANVAS SECTION LABELS (Original / Preview headers)
   ══════════════════════════════════════════════════════════════════════ */
QLabel#canvas_section_label {
    background-color: %(bg_raised)s;
    color: %(text_secondary)s;
    font-size: 11px;
    font-weight: 600;
    padding: 4px 12px;
    border-bottom: 1px solid %(border)s;
    min-height: 22px;
}

/* ══════════════════════════════════════════════════════════════════════
   DASHBOARD — STAT CARDS
   ══════════════════════════════════════════════════════════════════════ */
QFrame#stat_card {
    background-color: %(bg_surface)s;
    border: 1px solid %(border)s;
    border-radius: 16px;
}

QLabel#stat_value {
    font-size: 26px;
    font-weight: 700;
    color: %(text_primary)s;
}

QLabel#stat_label {
    font-size: 12px;
    font-weight: 500;
    color: %(text_secondary)s;
}

/* ══════════════════════════════════════════════════════════════════════
   AUDIT TABLE — ENTITY TYPE BADGE
   ══════════════════════════════════════════════════════════════════════ */
QLabel#entity_badge {
    border-radius: 6px;
    padding: 2px 8px;
    font-size: 11px;
    font-weight: 600;
}

/* ══════════════════════════════════════════════════════════════════════
   SIDE NAV — ITEM LABELS (text below icon buttons)
   ══════════════════════════════════════════════════════════════════════ */
QLabel#nav_item_label {
    color: rgba(255, 255, 255, 0.45);
    font-size: 10px;
    font-weight: 500;
    padding: 0px;
    background: transparent;
    border: none;
}

/* ══════════════════════════════════════════════════════════════════════
   EMPTY STATE
   ══════════════════════════════════════════════════════════════════════ */
QLabel#empty_icon     { font-size: 44px; color: %(text_muted)s; }
QLabel#empty_title    { font-size: 15px; font-weight: 600; color: %(text_secondary)s; }
QLabel#empty_subtitle { font-size: 13px; color: %(text_muted)s; }

/* ══════════════════════════════════════════════════════════════════════
   FILES PAGE — MODE TAB BAR (Desensitize / Restore toggle)
   ══════════════════════════════════════════════════════════════════════ */
QPushButton#mode_tab_btn {
    background: transparent;
    color: %(text_secondary)s;
    border: none;
    border-bottom: 2px solid transparent;
    border-radius: 0px;
    padding: 8px 20px;
    font-size: 13px;
    font-weight: 500;
    min-height: 40px;
}
QPushButton#mode_tab_btn:checked {
    color: %(text_primary)s;
    border-bottom: 2px solid %(text_primary)s;
    font-weight: 600;
}
QPushButton#mode_tab_btn:hover:!checked {
    color: %(text_primary)s;
    background-color: %(bg_hover)s;
}
"""


def get_stylesheet() -> str:
    """Compile and return the current stylesheet (light or dark)."""
    return _QSS_TEMPLATE % {**PALETTE, "arrow_down": _ARROW_SVG}


# Backward-compatible alias — static snapshot taken at import time (light mode).
# Always call get_stylesheet() after a theme toggle to get the updated sheet.
APP_STYLESHEET: str = get_stylesheet()
