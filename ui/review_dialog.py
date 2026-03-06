"""
Human-in-the-loop review dialog.

Workflow:
  1.  Pre-scan worker collects all unique entities across all files.
  2.  ReviewDialog shows them one by one.
  3.  For each entity the user chooses a named replacement (preset card)
      or types a custom one, OR clicks "Keep" to whitelist it.
  4.  The confirmed mapping is passed back to the main window which
      re-runs processing using engine.set_approved_mapping().
"""
from dataclasses import dataclass, field
from typing import List, Optional, Dict
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QSplitter,
    QLabel, QPushButton, QLineEdit, QListWidget, QListWidgetItem,
    QFrame, QScrollArea, QWidget, QTextEdit, QSizePolicy,
    QButtonGroup,
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QFont, QColor

from core.entities import EntityType
from ui.i18n import tr, tr_entity_type, get_language
from ui.styles import PALETTE


# ──────────────────────────────────────────────────────────────────────────────
# Data classes
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class ReviewItem:
    original_text: str
    entity_type: EntityType
    occurrences: int
    contexts: List[str] = field(default_factory=list)
    # Set by the user during review:
    replacement: Optional[str] = None   # None = not yet decided
    kept: bool = False                  # True = user chose "keep"

    @property
    def is_decided(self) -> bool:
        return self.kept or self.replacement is not None

    @property
    def display_decision(self) -> str:
        if self.kept:
            return tr("review_keep_label")
        if self.replacement:
            return self.replacement
        return ""


# ──────────────────────────────────────────────────────────────────────────────
# Preset name manager
# ──────────────────────────────────────────────────────────────────────────────

class PresetManager:
    """
    Tracks named slots: Company A–D, Person A–D, etc.
    Once a slot is assigned to an original_text it stays assigned.
    """

    SLOT_LABELS_ZH = {
        EntityType.ORGANIZATION: ["公司甲", "公司乙", "公司丙", "公司丁"],
        EntityType.PERSON:        ["人员甲", "人员乙", "人员丙", "人员丁"],
        EntityType.ADDRESS:       ["地址甲", "地址乙", "地址丙"],
        "default":                ["实体甲", "实体乙", "实体丙", "实体丁"],
    }
    SLOT_LABELS_EN = {
        EntityType.ORGANIZATION: ["Company A", "Company B", "Company C", "Company D"],
        EntityType.PERSON:        ["Person A",  "Person B",  "Person C",  "Person D"],
        EntityType.ADDRESS:       ["Address A", "Address B", "Address C"],
        "default":                ["Entity A",  "Entity B",  "Entity C",  "Entity D"],
    }

    def __init__(self):
        # slot_label → original_text (or None if free)
        self._assignments: Dict[str, Optional[str]] = {}

    def get_slots(self, entity_type: EntityType) -> List[str]:
        lang = get_language()
        table = self.SLOT_LABELS_ZH if lang == "zh" else self.SLOT_LABELS_EN
        return table.get(entity_type, table["default"])

    def assigned_to(self, slot_label: str) -> Optional[str]:
        return self._assignments.get(slot_label)

    def slot_for(self, original_text: str) -> Optional[str]:
        """Return the slot label already assigned to this text, if any."""
        norm = original_text.lower()
        for slot, assigned in self._assignments.items():
            if assigned is not None and assigned.lower() == norm:
                return slot
        return None

    def assign(self, slot_label: str, original_text: str):
        # Free previous assignment of original_text if it existed
        for k in list(self._assignments.keys()):
            if self._assignments[k] is not None and \
               self._assignments[k].lower() == original_text.lower():
                self._assignments[k] = None
        self._assignments[slot_label] = original_text

    def free_slot(self, slot_label: str):
        self._assignments[slot_label] = None


# ──────────────────────────────────────────────────────────────────────────────
# Main review dialog
# ──────────────────────────────────────────────────────────────────────────────

class ReviewDialog(QDialog):
    """
    Shows all detected entities for human review before any document is modified.
    """

    def __init__(self, items: List[ReviewItem], parent=None):
        super().__init__(parent)
        self._items = items
        self._current_idx = 0
        self._preset_mgr = PresetManager()
        self._preset_buttons: List[QPushButton] = []
        self._keep_btn: Optional[QPushButton] = None
        self._custom_edit: Optional[QLineEdit] = None

        self.setWindowTitle(tr("review_title"))
        self.resize(860, 580)
        self.setMinimumSize(720, 480)
        self._build_ui()
        if self._items:
            self._show_item(0)

    # ── Build ──────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter)

        splitter.addWidget(self._build_left_panel())
        splitter.addWidget(self._build_right_panel())
        splitter.setSizes([240, 620])
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)

    # ── Left: entity queue ─────────────────────────────────────────────

    def _build_left_panel(self) -> QWidget:
        panel = QWidget()
        panel.setStyleSheet(f"QWidget {{ background-color: {PALETTE['bg_app']}; }}")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 16, 8, 16)
        layout.setSpacing(10)

        self._queue_header = QLabel()
        self._queue_header.setObjectName("section_title")
        layout.addWidget(self._queue_header)

        self._list_widget = QListWidget()
        self._list_widget.currentRowChanged.connect(self._on_list_selection)
        layout.addWidget(self._list_widget)

        # Populate list
        for item in self._items:
            lw_item = QListWidgetItem()
            lw_item.setSizeHint(QSize(200, 50))
            self._list_widget.addItem(lw_item)

        self._refresh_list()
        return panel

    def _refresh_list(self):
        total = len(self._items)
        done = sum(1 for it in self._items if it.is_decided)
        self._queue_header.setText(tr("review_queue_header", done=done, total=total))

        for idx, item in enumerate(self._items):
            lw_item = self._list_widget.item(idx)
            if lw_item is None:
                continue

            # Icon
            if item.kept:
                icon = "⊘"
                color = PALETTE["warning"]
            elif item.replacement:
                icon = "✓"
                color = PALETTE["success"]
            else:
                icon = "○"
                color = PALETTE["text_secondary"]

            label = (
                f'<span style="color:{color}; font-size:14px;">{icon}</span> '
                f'<b>{item.original_text[:22]}</b>'
                f'{"..." if len(item.original_text) > 22 else ""}<br>'
                f'<span style="color:{PALETTE["text_secondary"]}; font-size:11px;">'
                f'{tr_entity_type(item.entity_type.value)} · {item.occurrences}×'
                f'{"  " + item.display_decision if item.is_decided else ""}'
                f'</span>'
            )
            lbl = QLabel(label)
            lbl.setWordWrap(False)
            lbl.setContentsMargins(4, 4, 4, 4)
            self._list_widget.setItemWidget(lw_item, lbl)

    # ── Right: detail + action panel ──────────────────────────────────

    def _build_right_panel(self) -> QWidget:
        panel = QWidget()
        panel.setStyleSheet(f"QWidget {{ background-color: {PALETTE['bg_surface']}; }}")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(16)

        # Entity name + metadata
        header_row = QHBoxLayout()
        self._entity_label = QLabel()
        self._entity_label.setObjectName("entity_text")
        self._entity_label.setWordWrap(True)
        header_row.addWidget(self._entity_label, 1)

        self._type_badge = QLabel()
        self._type_badge.setObjectName("badge_org")
        self._type_badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        header_row.addWidget(self._type_badge)
        layout.addLayout(header_row)

        self._meta_label = QLabel()
        self._meta_label.setObjectName("hint")
        layout.addWidget(self._meta_label)

        sep = QFrame(); sep.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep)

        # Context
        self._ctx_header = QLabel()
        self._ctx_header.setObjectName("hint")
        layout.addWidget(self._ctx_header)

        self._ctx_text = QTextEdit()
        self._ctx_text.setReadOnly(True)
        self._ctx_text.setMaximumHeight(100)
        self._ctx_text.setStyleSheet(
            f"QTextEdit {{ background: {PALETTE['bg_raised']}; border: 1px solid {PALETTE['border']}; "
            f"border-radius: 8px; padding: 8px; font-size: 12px; color: {PALETTE['text_secondary']}; }}"
        )
        layout.addWidget(self._ctx_text)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep2)

        # Preset buttons section
        self._preset_header = QLabel()
        self._preset_header.setObjectName("hint")
        layout.addWidget(self._preset_header)

        self._preset_container = QWidget()
        self._preset_flow = QHBoxLayout(self._preset_container)
        self._preset_flow.setContentsMargins(0, 0, 0, 0)
        self._preset_flow.setSpacing(8)
        layout.addWidget(self._preset_container)

        # Custom input row
        custom_row = QHBoxLayout()
        self._custom_label = QLabel()
        self._custom_label.setObjectName("hint")
        custom_row.addWidget(self._custom_label)
        self._custom_edit = QLineEdit()
        self._custom_edit.setPlaceholderText(tr("review_custom_placeholder"))
        self._custom_edit.returnPressed.connect(self._on_custom_confirm)
        custom_row.addWidget(self._custom_edit, 1)
        self._custom_confirm_btn = QPushButton(tr("review_confirm_custom"))
        self._custom_confirm_btn.clicked.connect(self._on_custom_confirm)
        custom_row.addWidget(self._custom_confirm_btn)
        layout.addLayout(custom_row)

        # Keep button
        keep_row = QHBoxLayout()
        self._keep_btn = QPushButton(tr("review_keep_btn"))
        self._keep_btn.setObjectName("keep_btn")
        self._keep_btn.setCheckable(True)
        self._keep_btn.clicked.connect(self._on_keep_toggled)
        keep_row.addWidget(self._keep_btn)
        keep_row.addStretch()
        layout.addLayout(keep_row)

        layout.addStretch()

        sep3 = QFrame(); sep3.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(sep3)

        # Navigation bar
        nav_row = QHBoxLayout()
        self._prev_btn = QPushButton(tr("review_prev"))
        self._prev_btn.setObjectName("secondary")
        self._prev_btn.clicked.connect(self._go_prev)
        nav_row.addWidget(self._prev_btn)

        self._nav_label = QLabel()
        self._nav_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._nav_label.setObjectName("hint")
        nav_row.addWidget(self._nav_label, 1)

        self._next_btn = QPushButton(tr("review_next"))
        self._next_btn.clicked.connect(self._go_next)
        nav_row.addWidget(self._next_btn)

        self._apply_btn = QPushButton(tr("review_apply"))
        self._apply_btn.setObjectName("start_btn")
        self._apply_btn.clicked.connect(self._on_apply)
        nav_row.addWidget(self._apply_btn)
        layout.addLayout(nav_row)

        return panel

    # ── Show item ──────────────────────────────────────────────────────

    def _show_item(self, idx: int):
        if not self._items or idx < 0 or idx >= len(self._items):
            return
        self._current_idx = idx
        item = self._items[idx]

        # Update list selection (block signal to avoid recursion)
        self._list_widget.blockSignals(True)
        self._list_widget.setCurrentRow(idx)
        self._list_widget.blockSignals(False)

        # Header
        self._entity_label.setText(item.original_text)
        self._type_badge.setText(tr_entity_type(item.entity_type.value))

        occ_text = tr("review_occurrences", n=item.occurrences)
        self._meta_label.setText(occ_text)

        # Context
        self._ctx_header.setText(tr("review_context_header"))
        if item.contexts:
            ctx_html = "<br>".join(
                f"…{c}…" for c in item.contexts[:3]
            )
            self._ctx_text.setHtml(ctx_html)
        else:
            self._ctx_text.setPlainText(tr("review_no_context"))

        # Preset buttons
        self._rebuild_presets(item)

        # Keep button state
        self._keep_btn.setChecked(item.kept)

        # Custom edit
        if item.replacement and not any(
            item.replacement == s
            for s in self._preset_mgr.get_slots(item.entity_type)
        ):
            self._custom_edit.setText(item.replacement)
        else:
            self._custom_edit.clear()

        # Nav
        self._nav_label.setText(f"{idx + 1} / {len(self._items)}")
        self._prev_btn.setEnabled(idx > 0)
        self._next_btn.setEnabled(idx < len(self._items) - 1)
        total = len(self._items)
        done = sum(1 for it in self._items if it.is_decided)
        all_done = done == total
        self._apply_btn.setText(
            tr("review_apply") if not all_done
            else tr("review_apply_done", done=done, total=total)
        )

    def _rebuild_presets(self, item: ReviewItem):
        """Rebuild the preset buttons row for the current entity type."""
        # Clear old buttons
        while self._preset_flow.count():
            w = self._preset_flow.takeAt(0).widget()
            if w:
                w.deleteLater()
        self._preset_buttons.clear()

        slots = self._preset_mgr.get_slots(item.entity_type)
        for slot_label in slots:
            btn = QPushButton(slot_label)
            btn.setObjectName("preset_btn")
            btn.setCheckable(True)

            assigned = self._preset_mgr.assigned_to(slot_label)
            if assigned is not None and assigned.lower() != item.original_text.lower():
                btn.setEnabled(False)
                btn.setToolTip(f"{assigned}")
            elif assigned is not None and assigned.lower() == item.original_text.lower():
                btn.setChecked(True)
            elif item.replacement == slot_label:
                btn.setChecked(True)

            btn.clicked.connect(lambda checked, sl=slot_label: self._on_preset_clicked(sl))
            self._preset_flow.addWidget(btn)
            self._preset_buttons.append(btn)

        self._preset_flow.addStretch()
        self._preset_header.setText(tr("review_preset_header"))
        self._custom_label.setText(tr("review_custom_label"))

    # ── Slots ──────────────────────────────────────────────────────────

    def _on_list_selection(self, row: int):
        if row >= 0:
            self._show_item(row)

    def _on_preset_clicked(self, slot_label: str):
        item = self._items[self._current_idx]
        if item.replacement == slot_label:
            # Deselect
            item.replacement = None
            self._preset_mgr.free_slot(slot_label)
        else:
            item.replacement = slot_label
            item.kept = False
            self._preset_mgr.assign(slot_label, item.original_text)
            self._custom_edit.clear()
        self._rebuild_presets(item)
        self._keep_btn.setChecked(False)
        self._refresh_list()
        self._show_item(self._current_idx)

    def _on_custom_confirm(self):
        text = self._custom_edit.text().strip()
        if not text:
            return
        item = self._items[self._current_idx]
        item.replacement = text
        item.kept = False
        # Free any preset slot for this item
        for slot in self._preset_mgr.get_slots(item.entity_type):
            if self._preset_mgr.assigned_to(slot) is not None and \
               self._preset_mgr.assigned_to(slot).lower() == item.original_text.lower():
                self._preset_mgr.free_slot(slot)
        self._rebuild_presets(item)
        self._keep_btn.setChecked(False)
        self._refresh_list()

    def _on_keep_toggled(self, checked: bool):
        item = self._items[self._current_idx]
        item.kept = checked
        if checked:
            item.replacement = None
            # Free any preset slot
            for slot in self._preset_mgr.get_slots(item.entity_type):
                if self._preset_mgr.assigned_to(slot) is not None and \
                   self._preset_mgr.assigned_to(slot).lower() == item.original_text.lower():
                    self._preset_mgr.free_slot(slot)
            self._rebuild_presets(item)
            self._custom_edit.clear()
        self._refresh_list()

    def _go_prev(self):
        if self._current_idx > 0:
            self._show_item(self._current_idx - 1)

    def _go_next(self):
        if self._current_idx < len(self._items) - 1:
            self._show_item(self._current_idx + 1)

    def _on_apply(self):
        self.accept()

    # ── Result ─────────────────────────────────────────────────────────

    def get_approved_mapping(self) -> Dict[str, Optional[str]]:
        """
        Returns {original_text_lower: replacement_or_None}
          - replacement str  → replace with this
          - None             → keep (skip)
        Only includes decided items.
        """
        mapping = {}
        for item in self._items:
            if item.kept:
                mapping[item.original_text.lower()] = None   # keep = skip
            elif item.replacement:
                mapping[item.original_text.lower()] = item.replacement
        return mapping
