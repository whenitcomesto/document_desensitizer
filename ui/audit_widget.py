"""
Audit log tab: shows all replacements made, supports CSV export and log clearing.
Redesigned: minimal divider-only table, coloured entity-type badges, empty state.
"""
import csv
from pathlib import Path
from typing import List

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTableWidget, QTableWidgetItem, QLabel,
    QHeaderView, QFileDialog, QAbstractItemView,
    QMessageBox, QFrame, QGraphicsDropShadowEffect,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor

from core.entities import AuditEntry
from ui.i18n import tr, tr_entity_type
from ui.styles import PALETTE, get_entity_color


# Badge background/foreground for each entity type (light-mode defaults used inline)
_BADGE_STYLE: dict = {
    "person":        ("#BFDBFE", "#1D4ED8"),
    "organization":  ("#FED7AA", "#C2410C"),
    "address":       ("#BBF7D0", "#15803D"),
    "email":         ("#E9D5FF", "#7C3AED"),
    "phone":         ("#A5F3FC", "#0E7490"),
    "chinese_id":    ("#FECACA", "#DC2626"),
    "passport":      ("#FBCFE8", "#BE185D"),
    "bank_card":     ("#FDE68A", "#D97706"),
    "social_credit": ("#CCFBF1", "#0F766E"),
    "url":           ("#C7D2FE", "#4338CA"),
    "custom":        ("#E5E7EB", "#374151"),
}


def _make_badge(type_str: str) -> QLabel:
    """Return a styled QLabel badge for an entity type."""
    bg, fg = _BADGE_STYLE.get(type_str, ("#E5E7EB", "#374151"))
    label = QLabel(tr_entity_type(type_str))
    label.setObjectName("entity_badge")
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        f"QLabel {{ background-color: {bg}; color: {fg}; "
        f"border-radius: 6px; padding: 2px 8px; "
        f"font-size: 11px; font-weight: 600; border: none; }}"
    )
    return label


class AuditWidget(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entries: List[AuditEntry] = []
        self._build_ui()

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build_ui(self):
        # Outer layout: sits on the page background (bg_app gray)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(24, 20, 24, 20)
        outer.setSpacing(0)

        # Card wrapper — matches Dashboard stat_card style
        card = QFrame()
        card.setObjectName("stat_card")
        fx = QGraphicsDropShadowEffect(card)
        fx.setBlurRadius(20)
        fx.setColor(QColor(0, 0, 0, 18))
        fx.setOffset(0, 4)
        card.setGraphicsEffect(fx)
        outer.addWidget(card)

        # Inner layout inside the card
        layout = QVBoxLayout(card)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        # Top bar
        top_bar = QHBoxLayout()
        self._summary_label = QLabel("")
        self._summary_label.setObjectName("status_label")
        top_bar.addWidget(self._summary_label)
        top_bar.addStretch()

        self._btn_export = QPushButton()
        self._btn_export.setObjectName("secondary")
        self._btn_export.clicked.connect(self._export_csv)
        top_bar.addWidget(self._btn_export)

        self._btn_clear = QPushButton()
        self._btn_clear.setObjectName("danger")
        self._btn_clear.clicked.connect(self._clear_log)
        top_bar.addWidget(self._btn_clear)

        layout.addLayout(top_bar)

        # ── Minimal table ──────────────────────────────────────────────
        self._table = QTableWidget()
        self._table.setObjectName("minimal_table")
        self._table.setColumnCount(5)
        self._table.setShowGrid(False)
        self._table.setAlternatingRowColors(False)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setSortingEnabled(True)
        self._table.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(self._table)

        # ── Empty state ────────────────────────────────────────────────
        self._empty_widget = QWidget()
        empty_lay = QVBoxLayout(self._empty_widget)
        empty_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty_lay.setSpacing(8)

        icon_lbl = QLabel("📋")
        icon_lbl.setObjectName("empty_icon")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_title = QLabel()
        self._empty_title.setObjectName("empty_title")
        self._empty_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_sub = QLabel()
        self._empty_sub.setObjectName("empty_subtitle")
        self._empty_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_sub.setWordWrap(True)

        empty_lay.addWidget(icon_lbl)
        empty_lay.addWidget(self._empty_title)
        empty_lay.addWidget(self._empty_sub)
        layout.addWidget(self._empty_widget)

        self._refresh_texts()
        self._refresh_view()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def add_entries(self, entries: List[AuditEntry]):
        self._entries.extend(entries)
        self._refresh_view()

    def clear(self):
        self._entries.clear()
        self._refresh_view()

    def retranslate(self):
        self._refresh_texts()
        self._refresh_view()

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _refresh_texts(self):
        self._btn_export.setText(tr("btn_export_csv"))
        self._btn_clear.setText(tr("btn_clear_log"))
        self._empty_title.setText(tr("audit_empty_title"))
        self._empty_sub.setText(tr("audit_empty"))
        headers = [
            tr("audit_col_file"),
            tr("audit_col_type"),
            tr("audit_col_original"),
            tr("audit_col_placeholder"),
            tr("audit_col_location"),
        ]
        self._table.setHorizontalHeaderLabels(headers)

    def _refresh_view(self):
        has_data = bool(self._entries)
        self._table.setVisible(has_data)
        self._empty_widget.setVisible(not has_data)
        self._btn_export.setEnabled(has_data)
        self._btn_clear.setEnabled(has_data)

        if has_data:
            file_count = len({e.file_name for e in self._entries})
            self._summary_label.setText(
                tr("audit_summary", count=len(self._entries), files=file_count)
            )
            self._populate_table()
        else:
            self._summary_label.setText("")

    def _populate_table(self):
        self._table.setSortingEnabled(False)
        self._table.setRowCount(len(self._entries))

        for row, entry in enumerate(self._entries):
            etype_str = entry.entity_type.value

            # Col 0 — file name
            t0 = QTableWidgetItem(entry.file_name)
            t0.setFlags(t0.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, 0, t0)

            # Col 1 — entity type badge
            # setItem FIRST (provides sort data), then setCellWidget overlays visually
            sort_item = QTableWidgetItem(tr_entity_type(etype_str))
            sort_item.setFlags(sort_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, 1, sort_item)
            badge = _make_badge(etype_str)
            cell_wrap = QWidget()
            cell_lay = QHBoxLayout(cell_wrap)
            cell_lay.setContentsMargins(8, 4, 8, 4)
            cell_lay.addWidget(badge)
            cell_lay.addStretch()
            self._table.setCellWidget(row, 1, cell_wrap)

            # Col 2 — original text
            t2 = QTableWidgetItem(entry.original_text)
            t2.setFlags(t2.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._table.setItem(row, 2, t2)

            # Col 3 — placeholder
            t3 = QTableWidgetItem(entry.placeholder)
            t3.setFlags(t3.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t3.setForeground(QColor(PALETTE["accent"]))
            self._table.setItem(row, 3, t3)

            # Col 4 — location
            t4 = QTableWidgetItem(entry.location)
            t4.setFlags(t4.flags() & ~Qt.ItemFlag.ItemIsEditable)
            t4.setForeground(QColor(PALETTE["text_secondary"]))
            self._table.setItem(row, 4, t4)

            # Row height
            self._table.setRowHeight(row, 40)

        # Column widths
        self._table.setColumnWidth(0, 160)
        self._table.setColumnWidth(1, 140)
        self._table.setColumnWidth(2, 200)
        self._table.setColumnWidth(3, 130)

        self._table.setSortingEnabled(True)

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("export_csv_title"),
            str(Path.home() / "audit_log.csv"),
            tr("export_csv_filter"),
        )
        if not path:
            return
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow([
                    tr("audit_col_file"),
                    tr("audit_col_type"),
                    tr("audit_col_original"),
                    tr("audit_col_placeholder"),
                    tr("audit_col_location"),
                ])
                for entry in self._entries:
                    writer.writerow([
                        entry.file_name,
                        tr_entity_type(entry.entity_type.value),
                        entry.original_text,
                        entry.placeholder,
                        entry.location,
                    ])
        except Exception as exc:
            QMessageBox.critical(self, tr("dialog_error_title"), str(exc))

    def _clear_log(self):
        self.clear()
