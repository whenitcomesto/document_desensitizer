"""
Dashboard overview page.
Shows session statistics, top-replaced entities table, and a recent-replacements mini-table.
"""
from collections import Counter
from typing import Dict, List, Tuple

from PyQt6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QLabel, QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QGraphicsDropShadowEffect,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from ui.styles import PALETTE
from ui.i18n import tr, tr_entity_type

# ---------------------------------------------------------------------------
# Colours — reused by both the recent table and top-entities table
# ---------------------------------------------------------------------------

_ENTITY_COLORS: Dict[str, str] = {
    "person":        "#818CF8",
    "organization":  "#FB923C",
    "address":       "#34D399",
    "email":         "#C084FC",
    "phone":         "#22D3EE",
    "chinese_id":    "#F87171",
    "passport":      "#F472B6",
    "bank_card":     "#FBBF24",
    "social_credit": "#2DD4BF",
    "url":           "#A78BFA",
    "custom":        "#9CA3AF",
}

# (icon, icon_bg, icon_fg) for each of the 5 stat cards
_CARD_META = [
    ("🗂",  "#EDE9FE", "#7C3AED"),  # files processed
    ("🔍",  "#FEF3C7", "#D97706"),  # entities found
    ("✓",  "#D1FAE5", "#059669"),  # replacements made
    ("✏️", "#CCFBF1", "#0F766E"),  # custom terms
    ("🛡",  "#DBEAFE", "#2563EB"),  # whitelist terms
]


def _make_shadow(parent) -> QGraphicsDropShadowEffect:
    fx = QGraphicsDropShadowEffect(parent)
    fx.setBlurRadius(16)
    fx.setColor(QColor(0, 0, 0, 20))
    fx.setOffset(0, 3)
    return fx


# ---------------------------------------------------------------------------
# Stat card
# ---------------------------------------------------------------------------

class _StatCard(QFrame):
    def __init__(self, icon: str, icon_bg: str, icon_fg: str, parent=None):
        super().__init__(parent)
        self.setObjectName("stat_card")
        self.setGraphicsEffect(_make_shadow(self))
        self.setMinimumHeight(88)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(14)

        # Coloured icon badge
        self._icon_lbl = QLabel(icon)
        self._icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._icon_lbl.setFixedSize(44, 44)
        self._icon_lbl.setStyleSheet(
            f"QLabel {{ background-color: {icon_bg}; color: {icon_fg}; "
            f"font-size: 20px; border-radius: 11px; border: none; }}"
        )
        lay.addWidget(self._icon_lbl)

        # Text column
        col = QVBoxLayout()
        col.setSpacing(2)
        self._value_lbl = QLabel("0")
        self._value_lbl.setObjectName("stat_value")
        self._title_lbl = QLabel()
        self._title_lbl.setObjectName("stat_label")
        col.addWidget(self._value_lbl)
        col.addWidget(self._title_lbl)
        lay.addLayout(col)
        lay.addStretch()

    def set_value(self, n: int) -> None:
        self._value_lbl.setText(f"{n:,}")

    def set_title(self, title: str) -> None:
        self._title_lbl.setText(title)


# ---------------------------------------------------------------------------
# Dashboard widget
# ---------------------------------------------------------------------------

class DashboardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._build_ui()
        self.retranslate()

    # ── Build ───────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 24)
        root.setSpacing(20)

        # Title row
        title_row = QHBoxLayout()
        self._title_lbl = QLabel()
        self._title_lbl.setObjectName("section_title")
        self._subtitle_lbl = QLabel()
        self._subtitle_lbl.setObjectName("stat_label")
        title_row.addWidget(self._title_lbl)
        title_row.addStretch()
        title_row.addWidget(self._subtitle_lbl)
        root.addLayout(title_row)

        # 5 stat cards
        cards_row = QHBoxLayout()
        cards_row.setSpacing(12)
        self._cards: List[_StatCard] = []
        for icon, bg, fg in _CARD_META:
            card = _StatCard(icon, bg, fg)
            self._cards.append(card)
            cards_row.addWidget(card)
        root.addLayout(cards_row)

        # Bottom: top entities card (left, 1:1) + recent replacements card (right)
        bottom = QHBoxLayout()
        bottom.setSpacing(16)
        bottom.addWidget(self._build_top_entities_card(), 1)
        bottom.addWidget(self._build_recent_card(), 1)
        root.addLayout(bottom, 1)

    def _build_top_entities_card(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("stat_card")
        frame.setGraphicsEffect(_make_shadow(frame))
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        self._top_title = QLabel()
        self._top_title.setObjectName("stat_label")
        lay.addWidget(self._top_title)

        self._top_tbl = QTableWidget()
        self._top_tbl.setColumnCount(3)
        self._top_tbl.setShowGrid(False)
        self._top_tbl.setAlternatingRowColors(False)
        self._top_tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._top_tbl.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._top_tbl.verticalHeader().setVisible(False)
        hdr = self._top_tbl.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._top_tbl.setColumnWidth(1, 120)
        self._top_tbl.setFrameShape(QFrame.Shape.NoFrame)
        self._top_tbl.setStyleSheet(
            "QTableWidget { border: none; }"
            "QHeaderView::section { font-size: 11px; }"
        )
        lay.addWidget(self._top_tbl, 1)
        return frame

    def _build_recent_card(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("stat_card")
        frame.setGraphicsEffect(_make_shadow(frame))
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(20, 16, 20, 16)
        lay.setSpacing(10)

        self._recent_title = QLabel()
        self._recent_title.setObjectName("stat_label")
        lay.addWidget(self._recent_title)

        self._recent_tbl = QTableWidget()
        self._recent_tbl.setColumnCount(2)
        self._recent_tbl.setShowGrid(False)
        self._recent_tbl.setAlternatingRowColors(False)
        self._recent_tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._recent_tbl.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._recent_tbl.verticalHeader().setVisible(False)
        self._recent_tbl.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self._recent_tbl.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents)
        self._recent_tbl.setFrameShape(QFrame.Shape.NoFrame)
        self._recent_tbl.setStyleSheet(
            "QTableWidget { border: none; }"
            "QHeaderView::section { font-size: 11px; }"
        )
        lay.addWidget(self._recent_tbl, 1)
        return frame

    # ── Public API ──────────────────────────────────────────────────────

    def update_stats(self, stats: dict) -> None:
        """
        stats keys:
          files        int
          entities     int
          replacements int
          custom_count int
          whitelist    int
          top_entities [(original_text, entity_type_str, count), ...]  sorted desc
          recent       [(original_text, entity_type_str), ...]
        """
        self._cards[0].set_value(stats.get("files", 0))
        self._cards[1].set_value(stats.get("entities", 0))
        self._cards[2].set_value(stats.get("replacements", 0))
        self._cards[3].set_value(stats.get("custom_count", 0))
        self._cards[4].set_value(stats.get("whitelist", 0))

        self._update_top_entities_table(stats.get("top_entities", []))
        self._update_recent_table(stats.get("recent", []))

    def retranslate(self) -> None:
        self._title_lbl.setText(tr("nav_dashboard"))
        self._subtitle_lbl.setText(tr("dash_subtitle"))
        titles = [
            tr("dash_files"),
            tr("dash_entities"),
            tr("dash_replacements"),
            tr("dash_custom_terms"),
            tr("dash_whitelist"),
        ]
        for card, title in zip(self._cards, titles):
            card.set_title(title)
        self._top_title.setText(tr("dash_top_entities"))
        self._top_tbl.setHorizontalHeaderLabels([
            tr("audit_col_original"),
            tr("audit_col_type"),
            tr("dash_top_col_count"),
        ])
        self._recent_title.setText(tr("dash_recent"))
        self._recent_tbl.setHorizontalHeaderLabels([
            tr("audit_col_original"),
            tr("audit_col_type"),
        ])

    # ── Internals ───────────────────────────────────────────────────────

    def _update_top_entities_table(
        self, top_entities: List[Tuple[str, str, int]]
    ) -> None:
        self._top_tbl.setRowCount(0)
        for original, type_str, count in top_entities[:10]:
            row = self._top_tbl.rowCount()
            self._top_tbl.insertRow(row)

            # Col 0 — original text (truncated)
            text = original[:30] + ("…" if len(original) > 30 else "")
            t0 = QTableWidgetItem(text)
            t0.setFlags(t0.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._top_tbl.setItem(row, 0, t0)

            # Col 1 — entity type (coloured)
            t1 = QTableWidgetItem(tr_entity_type(type_str))
            t1.setFlags(t1.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t1.setForeground(QColor(_ENTITY_COLORS.get(type_str, "#9CA3AF")))
            self._top_tbl.setItem(row, 1, t1)

            # Col 2 — count
            t2 = QTableWidgetItem(str(count))
            t2.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            t2.setFlags(t2.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t2.setForeground(QColor(PALETTE["accent"]))
            self._top_tbl.setItem(row, 2, t2)

        self._top_tbl.resizeRowsToContents()

    def _update_recent_table(self, recent: List[Tuple[str, str]]) -> None:
        self._recent_tbl.setRowCount(0)
        for original, type_str in recent[-14:]:
            row = self._recent_tbl.rowCount()
            self._recent_tbl.insertRow(row)

            text = original[:28] + ("…" if len(original) > 28 else "")
            t1   = QTableWidgetItem(text)
            t1.setFlags(t1.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._recent_tbl.setItem(row, 0, t1)

            t2 = QTableWidgetItem(tr_entity_type(type_str))
            t2.setFlags(t2.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t2.setForeground(QColor(_ENTITY_COLORS.get(type_str, "#9CA3AF")))
            self._recent_tbl.setItem(row, 1, t2)

        self._recent_tbl.resizeRowsToContents()
