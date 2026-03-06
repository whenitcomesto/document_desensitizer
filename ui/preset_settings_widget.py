"""
Preset Names settings tab.

Lets the user customise the quick-assign slot labels shown in the human
review panel (e.g. "Company A" / "公司甲") for each entity category.
Changes are persisted via PresetSlotsManager.
"""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QSizePolicy, QTabWidget,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from core.managers import PresetSlotsManager
from ui.i18n import tr
from ui.styles import PALETTE


# Entity type categories and their data keys
_CATEGORIES = [
    ("settings_cat_org",     "organization"),
    ("settings_cat_person",  "person"),
    ("settings_cat_address", "address"),
    ("settings_cat_default", "default"),
]


class _CategoryTab(QWidget):
    """One tab for a single entity category (Organization, Person…)."""

    def __init__(self, type_key: str, parent=None):
        super().__init__(parent)
        self._type_key = type_key
        self._build_ui()
        self._load()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        # Table: two editable columns (EN | ZH)
        self._table = QTableWidget()
        self._table.setColumnCount(2)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setDefaultSectionSize(200)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        lay.addWidget(self._table, 1)

        # Row-action buttons
        btn_row = QHBoxLayout()
        self._btn_add = QPushButton()
        self._btn_add.setObjectName("secondary")
        self._btn_add.clicked.connect(self._add_row)
        btn_row.addWidget(self._btn_add)

        self._btn_remove = QPushButton()
        self._btn_remove.setObjectName("danger")
        self._btn_remove.clicked.connect(self._remove_rows)
        btn_row.addWidget(self._btn_remove)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        self._retranslate()

    def _retranslate(self):
        self._table.setHorizontalHeaderLabels([
            tr("settings_col_en"), tr("settings_col_zh"),
        ])
        self._btn_add.setText(tr("settings_add_row"))
        self._btn_remove.setText(tr("settings_remove_row"))

    def _load(self):
        data = PresetSlotsManager.get_all()
        en_slots = data["en"].get(self._type_key, [])
        zh_slots = data["zh"].get(self._type_key, [])
        n = max(len(en_slots), len(zh_slots))
        self._table.setRowCount(n)
        for i in range(n):
            self._table.setItem(i, 0, QTableWidgetItem(
                en_slots[i] if i < len(en_slots) else ""
            ))
            self._table.setItem(i, 1, QTableWidgetItem(
                zh_slots[i] if i < len(zh_slots) else ""
            ))

    def _add_row(self):
        row = self._table.rowCount()
        self._table.insertRow(row)
        self._table.setItem(row, 0, QTableWidgetItem(""))
        self._table.setItem(row, 1, QTableWidgetItem(""))
        self._table.editItem(self._table.item(row, 0))

    def _remove_rows(self):
        rows = sorted(
            {idx.row() for idx in self._table.selectedIndexes()},
            reverse=True,
        )
        for r in rows:
            self._table.removeRow(r)

    def get_slots(self) -> tuple[list, list]:
        """Return (en_slots, zh_slots) currently in the table."""
        en, zh = [], []
        for r in range(self._table.rowCount()):
            en_item = self._table.item(r, 0)
            zh_item = self._table.item(r, 1)
            en_val = (en_item.text().strip() if en_item else "")
            zh_val = (zh_item.text().strip() if zh_item else "")
            if en_val or zh_val:
                en.append(en_val)
                zh.append(zh_val)
        return en, zh

    def retranslate(self):
        self._retranslate()


class PresetSettingsWidget(QWidget):
    """
    Full settings tab: four sub-tabs (Organization / Person / Address / Other),
    each editable. A single Save button persists to preset_slots.json.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cat_tabs: dict[str, _CategoryTab] = {}
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(12)

        # Title + hint
        self._title_lbl = QLabel()
        self._title_lbl.setObjectName("section_title")
        outer.addWidget(self._title_lbl)

        self._hint_lbl = QLabel()
        self._hint_lbl.setObjectName("status_label")
        self._hint_lbl.setWordWrap(True)
        outer.addWidget(self._hint_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        outer.addWidget(sep)

        # Sub-tabs per entity category
        self._tabs = QTabWidget()
        for i18n_key, type_key in _CATEGORIES:
            tab = _CategoryTab(type_key)
            self._cat_tabs[type_key] = tab
            self._tabs.addTab(tab, tr(i18n_key))
        outer.addWidget(self._tabs, 1)

        # Bottom bar
        bot = QHBoxLayout()
        self._status_lbl = QLabel("")
        self._status_lbl.setObjectName("success_label")
        bot.addWidget(self._status_lbl)
        bot.addStretch()

        self._btn_reset = QPushButton()
        self._btn_reset.setObjectName("secondary")
        self._btn_reset.clicked.connect(self._on_reset)
        bot.addWidget(self._btn_reset)

        self._btn_save = QPushButton()
        self._btn_save.setObjectName("save_btn")
        self._btn_save.clicked.connect(self._on_save)
        bot.addWidget(self._btn_save)
        outer.addLayout(bot)

        self._retranslate_own()

    def _retranslate_own(self):
        self._title_lbl.setText(tr("settings_title"))
        self._hint_lbl.setText(tr("settings_hint"))
        self._btn_reset.setText(tr("settings_reset"))
        self._btn_save.setText(tr("settings_save"))
        for i, (i18n_key, type_key) in enumerate(_CATEGORIES):
            self._tabs.setTabText(i, tr(i18n_key))

    def _on_save(self):
        data: dict = {"en": {}, "zh": {}}
        for type_key, tab in self._cat_tabs.items():
            en_slots, zh_slots = tab.get_slots()
            data["en"][type_key] = en_slots
            data["zh"][type_key] = zh_slots
        PresetSlotsManager.save_all(data)
        # Force PresetManager in review_panel to pick up new slots on next use
        PresetSlotsManager.reload()
        self._status_lbl.setText(tr("settings_saved"))

    def _on_reset(self):
        PresetSlotsManager.save_all(PresetSlotsManager.defaults())
        PresetSlotsManager.reload()
        for tab in self._cat_tabs.values():
            tab._load()
        self._status_lbl.setText(tr("settings_saved"))

    def retranslate(self):
        self._retranslate_own()
        for tab in self._cat_tabs.values():
            tab.retranslate()
