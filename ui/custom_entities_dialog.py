"""
Custom entities tab.

Two sections:
  1.  自定义替换词 / Custom Terms to Replace
      – terms the engine will always desensitize, manually entered by user.
  2.  白名单 / Whitelist (Never Replace)
      – terms the engine will always skip; populated automatically when the
        user marks entities "keep" in the human-review panel.
"""
import json
from pathlib import Path
from typing import List

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QComboBox, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QMessageBox, QFrame,
    QScrollArea,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor

from core.entities import EntityType, ENTITY_CONFIG
from core.managers import WhitelistManager
from ui.i18n import tr, tr_entity_type

_DATA_FILE = Path(__file__).parent.parent / "data" / "custom_entities.json"


class CustomEntitiesWidget(QWidget):
    """Embedded tab widget for managing custom entities and whitelist."""

    entities_changed = pyqtSignal(list)   # emitted when replace-list is saved

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entries: List[dict] = []
        _DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
        self._load()
        self._build_ui()

    # ------------------------------------------------------------------
    # Persistence — replace list
    # ------------------------------------------------------------------

    def _load(self):
        if _DATA_FILE.exists():
            try:
                with open(_DATA_FILE, encoding="utf-8") as f:
                    self._entries = json.load(f)
                return
            except Exception:
                pass
        self._entries = []

    def _save(self):
        with open(_DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(self._entries, f, ensure_ascii=False, indent=2)
        self.entities_changed.emit(list(self._entries))

    def get_entries(self) -> List[dict]:
        return list(self._entries)

    # ------------------------------------------------------------------
    # Build
    # ------------------------------------------------------------------

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(20)
        scroll.setWidget(inner)
        outer.addWidget(scroll)

        # ── Section 1: Custom replace terms ──────────────────────────────
        self._replace_title = QLabel()
        self._replace_title.setObjectName("section_title")
        lay.addWidget(self._replace_title)

        self._hint_label = QLabel()
        self._hint_label.setObjectName("status_label")
        self._hint_label.setWordWrap(True)
        lay.addWidget(self._hint_label)

        # Input row
        input_row = QHBoxLayout()
        input_row.setSpacing(8)
        self._term_edit = QLineEdit()
        self._term_edit.returnPressed.connect(self._add_entry)
        input_row.addWidget(self._term_edit, 2)

        self._type_combo = QComboBox()
        self._populate_type_combo()
        input_row.addWidget(self._type_combo, 1)

        self._btn_add = QPushButton()
        self._btn_add.setObjectName("secondary")
        self._btn_add.clicked.connect(self._add_entry)
        input_row.addWidget(self._btn_add)
        lay.addLayout(input_row)

        # Replace table
        self._table = QTableWidget()
        self._table.setColumnCount(2)
        self._table.setMinimumHeight(180)
        self._table.setAlternatingRowColors(True)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._table.verticalHeader().setVisible(False)
        lay.addWidget(self._table)

        # Bottom bar
        bottom_row = QHBoxLayout()
        self._status_label = QLabel("")
        self._status_label.setObjectName("success_label")
        bottom_row.addWidget(self._status_label)
        bottom_row.addStretch()
        self._btn_delete = QPushButton()
        self._btn_delete.setObjectName("danger")
        self._btn_delete.clicked.connect(self._delete_selected)
        bottom_row.addWidget(self._btn_delete)
        self._btn_save = QPushButton()
        self._btn_save.setObjectName("save_btn")
        self._btn_save.clicked.connect(self._on_save)
        bottom_row.addWidget(self._btn_save)
        lay.addLayout(bottom_row)

        # ── Divider ──────────────────────────────────────────────────────
        div = QFrame()
        div.setFrameShape(QFrame.Shape.HLine)
        div.setStyleSheet("color: #E2E2DC; margin: 8px 0;")
        lay.addWidget(div)

        # ── Section 2: Whitelist ──────────────────────────────────────────
        self._wl_title = QLabel()
        self._wl_title.setObjectName("section_title")
        lay.addWidget(self._wl_title)

        self._wl_hint = QLabel()
        self._wl_hint.setObjectName("status_label")
        self._wl_hint.setWordWrap(True)
        lay.addWidget(self._wl_hint)

        self._wl_table = QTableWidget()
        self._wl_table.setColumnCount(1)
        self._wl_table.setMinimumHeight(120)
        self._wl_table.setAlternatingRowColors(True)
        self._wl_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._wl_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._wl_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._wl_table.verticalHeader().setVisible(False)
        lay.addWidget(self._wl_table)

        wl_btn_row = QHBoxLayout()
        wl_btn_row.addStretch()
        self._btn_wl_remove = QPushButton()
        self._btn_wl_remove.setObjectName("danger")
        self._btn_wl_remove.clicked.connect(self._wl_remove_selected)
        wl_btn_row.addWidget(self._btn_wl_remove)
        self._btn_wl_clear = QPushButton()
        self._btn_wl_clear.setObjectName("danger")
        self._btn_wl_clear.clicked.connect(self._wl_clear)
        wl_btn_row.addWidget(self._btn_wl_clear)
        lay.addLayout(wl_btn_row)

        self._refresh_texts()
        self._populate_table()
        self._populate_whitelist_table()

    def _populate_type_combo(self):
        self._type_combo.clear()
        for etype in EntityType:
            self._type_combo.addItem(tr_entity_type(etype.value), etype.value)

    # ------------------------------------------------------------------
    # Retranslate
    # ------------------------------------------------------------------

    def retranslate(self):
        self._refresh_texts()
        current_data = self._type_combo.currentData()
        self._populate_type_combo()
        for i in range(self._type_combo.count()):
            if self._type_combo.itemData(i) == current_data:
                self._type_combo.setCurrentIndex(i)
                break
        self._table.setHorizontalHeaderLabels([
            tr("custom_col_text"), tr("custom_col_type"),
        ])
        self._wl_table.setHorizontalHeaderLabels([tr("whitelist_col_text")])
        self._populate_table()
        self._populate_whitelist_table()

    def _refresh_texts(self):
        self._replace_title.setText(tr("custom_replace_title"))
        self._hint_label.setText(tr("custom_hint"))
        self._term_edit.setPlaceholderText(tr("custom_placeholder_text"))
        self._btn_add.setText(tr("btn_add_term"))
        self._btn_delete.setText(tr("btn_delete_term"))
        self._btn_save.setText(tr("btn_save_terms"))
        self._table.setHorizontalHeaderLabels([
            tr("custom_col_text"), tr("custom_col_type"),
        ])
        self._wl_title.setText(tr("whitelist_section"))
        self._wl_hint.setText(tr("whitelist_hint"))
        self._wl_table.setHorizontalHeaderLabels([tr("whitelist_col_text")])
        self._btn_wl_remove.setText(tr("btn_remove_whitelist"))
        self._btn_wl_clear.setText(tr("btn_clear_whitelist"))

    # ------------------------------------------------------------------
    # Replace-list slots
    # ------------------------------------------------------------------

    def _add_entry(self):
        text = self._term_edit.text().strip()
        if not text:
            self._status_label.setObjectName("warning_label")
            self._status_label.setText(tr("custom_empty_warn"))
            return
        etype_value = self._type_combo.currentData()
        if not any(e["text"] == text for e in self._entries):
            self._entries.append({"text": text, "type": etype_value})
            self._populate_table()
        self._term_edit.clear()
        self._status_label.setText("")

    def _delete_selected(self):
        rows = sorted(
            {idx.row() for idx in self._table.selectedIndexes()},
            reverse=True,
        )
        for row in rows:
            if 0 <= row < len(self._entries):
                del self._entries[row]
        self._populate_table()

    def _on_save(self):
        self._save()
        self._status_label.setObjectName("success_label")
        self._status_label.setText(tr("custom_saved"))

    def _populate_table(self):
        self._table.setRowCount(len(self._entries))
        for row, entry in enumerate(self._entries):
            self._table.setItem(row, 0, QTableWidgetItem(entry.get("text", "")))
            self._table.setItem(row, 1, QTableWidgetItem(
                tr_entity_type(entry.get("type", "custom"))
            ))
        self._btn_delete.setEnabled(bool(self._entries))

    # ------------------------------------------------------------------
    # Whitelist slots
    # ------------------------------------------------------------------

    def _wl_remove_selected(self):
        rows = sorted(
            {idx.row() for idx in self._wl_table.selectedIndexes()},
            reverse=True,
        )
        entries = WhitelistManager.load()
        to_remove = [entries[r] for r in rows if 0 <= r < len(entries)]
        if to_remove:
            WhitelistManager.remove_entries(to_remove)
            self._populate_whitelist_table()

    def _wl_clear(self):
        reply = QMessageBox.question(
            self, tr("dialog_warn_title"),
            tr("whitelist_clear_confirm"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            WhitelistManager.clear()
            self._populate_whitelist_table()

    def _populate_whitelist_table(self):
        entries = WhitelistManager.load()
        self._wl_table.setRowCount(len(entries))
        for row, text in enumerate(entries):
            item = QTableWidgetItem(text)
            self._wl_table.setItem(row, 0, item)
        self._btn_wl_remove.setEnabled(bool(entries))
        self._btn_wl_clear.setEnabled(bool(entries))

    def reload_whitelist(self):
        """Called externally after review mode adds new whitelist entries."""
        self._populate_whitelist_table()
