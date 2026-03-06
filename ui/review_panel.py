"""
Inline human-review panel — Review Lab (IDE-style 3-pane layout).

Workflow
--------
1.  ScanWorker builds {filepath: (List[ReviewItem], full_doc_str)}.
2.  MainWindow creates TabbedReviewPanel and pushes it into the process stack.
3.  TabbedReviewPanel has one tab per file (SingleFileReview).
4.  SingleFileReview shows three panes:
        LEFT   — Entity tree (grouped by type, collapsible, click to select)
        MIDDLE — Document canvas (all entities highlighted, click to select)
        RIGHT  — Property inspector (type, preset, custom name, keep/clear)
    A bottom bar has the per-file output folder row and Submit button.
5.  When submitted, file_ready(filepath, mapping, output_dir) fires.
    cancelled() fires on Back.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PyQt6.QtCore import Qt, QSize, QTimer, pyqtSignal
from PyQt6.QtGui import QBrush, QColor, QTextCharFormat, QTextCursor, QTextOption
from PyQt6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPushButton,
    QScrollArea, QSizePolicy, QSplitter, QStackedWidget, QTabWidget,
    QTextEdit, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from core.entities import ENTITY_CONFIG, EntityType
from core.managers import CustomTypeManager, PresetSlotsManager, WhitelistManager
from ui.i18n import get_language, tr, tr_entity_type
from ui.styles import PALETTE, get_entity_color

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Data model
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ReviewItem:
    """One unique entity found during pre-scan, awaiting user decision."""
    original_text: str
    entity_type: EntityType
    occurrences: int
    contexts: List[str] = field(default_factory=list)
    full_contexts: List[Tuple[int, int]] = field(default_factory=list)
    custom_type_label: Optional[str] = None
    replacement: Optional[str] = None
    kept: bool = False
    first_position: int = 0

    @property
    def is_decided(self) -> bool:
        return self.kept or (self.replacement is not None)

    @property
    def display_type(self) -> str:
        if self.custom_type_label:
            return self.custom_type_label
        return tr_entity_type(self.entity_type.value)

    @property
    def display_decision(self) -> str:
        if self.kept:
            return tr("review_keep_label")
        return self.replacement or ""


# ─────────────────────────────────────────────────────────────────────────────
# Preset name manager
# ─────────────────────────────────────────────────────────────────────────────

class PresetManager:
    """Maps original_text → slot_label (multi-origin)."""
    _TYPE_KEY_MAP = {
        EntityType.ORGANIZATION: "organization",
        EntityType.PERSON:       "person",
        EntityType.ADDRESS:      "address",
    }

    def __init__(self):
        self._slot_for_text: Dict[str, str] = {}

    def get_slots(self, entity_type: EntityType) -> List[str]:
        lang     = get_language()
        type_key = self._TYPE_KEY_MAP.get(entity_type, "default")
        return PresetSlotsManager.get_slots(lang, type_key)

    def get_slot_for(self, original_text: str) -> Optional[str]:
        return self._slot_for_text.get(original_text.lower())

    def is_slot_used(self, slot_label: str) -> bool:
        return slot_label in self._slot_for_text.values()

    def texts_for_slot(self, slot_label: str) -> List[str]:
        return [k for k, v in self._slot_for_text.items() if v == slot_label]

    def assign(self, slot_label: str, original_text: str):
        norm = original_text.lower()
        old_slot = self._slot_for_text.get(norm)
        if old_slot and old_slot != slot_label:
            del self._slot_for_text[norm]
        self._slot_for_text[norm] = slot_label

    def free_slot(self, slot_label: str):
        to_remove = [k for k, v in self._slot_for_text.items() if v == slot_label]
        for k in to_remove:
            del self._slot_for_text[k]

    def free_for_text(self, original_text: str):
        self._slot_for_text.pop(original_text.lower(), None)


# ─────────────────────────────────────────────────────────────────────────────
# ClickableTextEdit — canvas widget
# ─────────────────────────────────────────────────────────────────────────────

class ClickableTextEdit(QTextEdit):
    """
    Read-only document canvas.
    • All entities highlighted simultaneously with per-type colors.
    • Clicking a highlighted span emits entity_clicked(item_idx).
    • Selecting a text range emits text_selected(str) for manual entity add.
    """
    entity_clicked = pyqtSignal(int)
    text_selected  = pyqtSignal(str)  # emitted when user drags to select text

    def __init__(self, items: List[ReviewItem], parent=None):
        super().__init__(parent)
        self._items = items       # shared list reference — mutations reflected immediately
        self.setObjectName("canvas_view")
        self.setReadOnly(True)
        self.setWordWrapMode(QTextOption.WrapMode.WordWrap)
        self.selectionChanged.connect(self._on_selection_changed)

    def _on_selection_changed(self):
        selected = self.textCursor().selectedText().strip()
        if selected:
            self.text_selected.emit(selected)

    def highlight_all(self, selected_idx: int = -1):
        """Rebuild ExtraSelections for every entity (all occurrences, all types)."""
        selections = []
        for idx, item in enumerate(self._items):
            bg_hex, fg_hex = get_entity_color(item.entity_type.value)
            is_sel = (idx == selected_idx)
            for (start, end) in item.full_contexts:
                sel = QTextEdit.ExtraSelection()
                cursor = QTextCursor(self.document())
                cursor.setPosition(start)
                cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
                fmt = QTextCharFormat()
                fmt.setBackground(QBrush(QColor(bg_hex)))
                fmt.setForeground(QBrush(QColor(fg_hex)))
                if is_sel:
                    fmt.setFontWeight(700)
                    fmt.setUnderlineStyle(
                        QTextCharFormat.UnderlineStyle.SingleUnderline
                    )
                sel.cursor = cursor
                sel.format = fmt
                selections.append(sel)
        self.setExtraSelections(selections)

    def scroll_to_entity(self, idx: int):
        """Scroll so that the first occurrence of entity[idx] is visible."""
        if 0 <= idx < len(self._items):
            item = self._items[idx]
            if item.full_contexts:
                cursor = QTextCursor(self.document())
                cursor.setPosition(item.full_contexts[0][0])
                self.setTextCursor(cursor)
                self.ensureCursorVisible()

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = self.cursorForPosition(event.pos()).position()
        for idx, item in enumerate(self._items):
            for (start, end) in item.full_contexts:
                if start <= pos < end:
                    self.entity_clicked.emit(idx)
                    return


# ─────────────────────────────────────────────────────────────────────────────
# Type-group emoji map
# ─────────────────────────────────────────────────────────────────────────────
_TYPE_EMOJI: Dict[str, str] = {
    "person":        "👤",
    "organization":  "🏢",
    "address":       "📍",
    "email":         "📧",
    "phone":         "📞",
    "chinese_id":    "🪪",
    "passport":      "🛂",
    "bank_card":     "💳",
    "social_credit": "🏛",
    "url":           "🔗",
    "custom":        "✏️",
}


# ─────────────────────────────────────────────────────────────────────────────
# SingleFileReview — 3-pane Review Lab
# ─────────────────────────────────────────────────────────────────────────────

class SingleFileReview(QWidget):
    """
    IDE-style review panel for a single file.

    Signals
    -------
    file_ready(filepath, mapping, output_dir_str)
    cancelled()
    """
    file_ready = pyqtSignal(str, dict, str)
    cancelled  = pyqtSignal()

    def __init__(self, filepath: str, items: List[ReviewItem],
                 full_doc: str, parent=None,
                 placeholder_lang: str = "zh",
                 default_output_dir: str = ""):
        super().__init__(parent)
        self._filepath           = filepath
        self._items              = list(items)
        self._full_doc           = full_doc
        self._placeholder_lang   = placeholder_lang
        self._default_output_dir = default_output_dir
        self._current_idx        = -1
        self._preset_mgr         = PresetManager()
        self._whitelist          = set(WhitelistManager.load())
        self._output_dir_override = ""
        self._tree_item_map: Dict[int, QTreeWidgetItem] = {}  # item_idx → leaf node
        self._type_group_nodes: Dict[str, QTreeWidgetItem] = {}

        self._build_ui()

    # ──────────────────────────────────────────────────────────────────
    # UI construction
    # ──────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header_bar())

        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setChildrenCollapsible(True)
        root.addWidget(self._splitter, 1)

        self._splitter.addWidget(self._build_tree_pane())
        self._splitter.addWidget(self._build_canvas_pane())
        self._splitter.addWidget(self._build_inspector_pane())
        self._splitter.setSizes([240, 520, 300])
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setStretchFactor(2, 0)

        root.addWidget(self._build_bottom_bar())

        # Initialise
        self._populate_tree()
        self._canvas.setPlainText(self._full_doc)
        self._canvas.highlight_all()
        if self._items:
            self._select_item(0)
        self._initial_texts()
        self._update_preview()

    def _build_header_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(52)
        bar.setStyleSheet(
            f"QWidget {{ background-color: {PALETTE['bg_surface']}; "
            f"border-bottom: 1px solid {PALETTE['border']}; }}"
        )
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(10)

        fname = Path(self._filepath).name
        self._file_label = QLabel(fname)
        self._file_label.setObjectName("section_title")
        lay.addWidget(self._file_label)

        lay.addStretch()

        self._progress_label = QLabel()
        self._progress_label.setObjectName("status_label")
        lay.addWidget(self._progress_label)

        return bar

    def _build_tree_pane(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("review_left_panel")
        frame.setMinimumWidth(160)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Manual add entity row
        add_row = QWidget()
        add_lay = QHBoxLayout(add_row)
        add_lay.setContentsMargins(8, 8, 8, 6)
        add_lay.setSpacing(6)
        self._add_input = QLineEdit()
        self._add_btn = QPushButton()
        self._add_btn.setObjectName("secondary")
        self._add_btn.clicked.connect(self._on_add_entity)
        self._add_input.returnPressed.connect(self._on_add_entity)
        add_lay.addWidget(self._add_input, 1)
        add_lay.addWidget(self._add_btn)
        lay.addWidget(add_row)

        # Entity tree
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setRootIsDecorated(True)
        self._tree.setIndentation(14)
        self._tree.itemClicked.connect(self._on_tree_item_clicked)
        lay.addWidget(self._tree, 1)

        # "Keep all remaining" — bulk action footer below the entity list.
        # Placed here (not in the header bar) so it reads as a natural
        # bulk-action for the list it sits beneath.
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {PALETTE['border']}; max-height: 1px;")
        lay.addWidget(sep)

        self._keep_remaining_btn = QPushButton()
        self._keep_remaining_btn.setObjectName("keep_remaining_btn")
        self._keep_remaining_btn.setFixedHeight(36)
        self._keep_remaining_btn.clicked.connect(self._on_keep_remaining)
        lay.addWidget(self._keep_remaining_btn)

        return frame

    def _build_canvas_pane(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        v_split = QSplitter(Qt.Orientation.Vertical)
        v_split.setChildrenCollapsible(False)

        # ── Top: original document canvas ──────────────────────────────
        orig_frame = QWidget()
        orig_lay = QVBoxLayout(orig_frame)
        orig_lay.setContentsMargins(0, 0, 0, 0)
        orig_lay.setSpacing(0)
        self._orig_lbl = QLabel()
        self._orig_lbl.setObjectName("canvas_section_label")
        orig_lay.addWidget(self._orig_lbl)
        self._canvas = ClickableTextEdit(self._items)
        self._canvas.entity_clicked.connect(self._select_item)
        self._canvas.text_selected.connect(self._on_canvas_text_selected)
        orig_lay.addWidget(self._canvas, 1)

        # ── Bottom: real-time replacement preview ──────────────────────
        prev_frame = QWidget()
        prev_lay = QVBoxLayout(prev_frame)
        prev_lay.setContentsMargins(0, 0, 0, 0)
        prev_lay.setSpacing(0)
        self._preview_lbl = QLabel()
        self._preview_lbl.setObjectName("canvas_section_label")
        prev_lay.addWidget(self._preview_lbl)
        self._preview_view = QTextEdit()
        self._preview_view.setObjectName("canvas_view")
        self._preview_view.setReadOnly(True)
        self._preview_view.setWordWrapMode(QTextOption.WrapMode.WordWrap)
        prev_lay.addWidget(self._preview_view, 1)

        v_split.addWidget(orig_frame)
        v_split.addWidget(prev_frame)
        v_split.setSizes([300, 200])
        v_split.setStretchFactor(0, 1)
        v_split.setStretchFactor(1, 0)

        lay.addWidget(v_split, 1)
        return w

    def _build_inspector_pane(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("inspector_frame")
        frame.setMinimumWidth(220)

        outer = QVBoxLayout(frame)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Two-page stack: empty / detail
        self._inspector_stack = QStackedWidget()
        outer.addWidget(self._inspector_stack, 1)

        # ── Empty page ──────────────────────────────────────────────
        empty_page = QWidget()
        ep_lay = QVBoxLayout(empty_page)
        ep_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._inspector_empty = QLabel()
        self._inspector_empty.setObjectName("inspector_empty")
        self._inspector_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._inspector_empty.setWordWrap(True)
        ep_lay.addWidget(self._inspector_empty)
        self._inspector_stack.addWidget(empty_page)

        # ── Detail page ─────────────────────────────────────────────
        detail_scroll = QScrollArea()
        detail_scroll.setWidgetResizable(True)
        detail_scroll.setFrameShape(QFrame.Shape.NoFrame)
        detail_page = QWidget()
        detail_scroll.setWidget(detail_page)
        d_lay = QVBoxLayout(detail_page)
        d_lay.setContentsMargins(14, 14, 14, 14)
        d_lay.setSpacing(10)

        # Entity name
        self._entity_name_lbl = QLabel()
        self._entity_name_lbl.setObjectName("inspector_entity_text")
        self._entity_name_lbl.setWordWrap(True)
        d_lay.addWidget(self._entity_name_lbl)

        # Occurrence count
        self._occ_lbl = QLabel()
        self._occ_lbl.setObjectName("inspector_occ")
        d_lay.addWidget(self._occ_lbl)

        # Separator
        sep1 = QFrame(); sep1.setFrameShape(QFrame.Shape.HLine)
        d_lay.addWidget(sep1)

        # Type combo row
        type_row = QHBoxLayout()
        self._type_lbl = QLabel()
        self._type_lbl.setObjectName("hint")
        self._type_combo = QComboBox()
        self._type_combo.currentIndexChanged.connect(self._on_type_changed)
        type_row.addWidget(self._type_lbl)
        type_row.addWidget(self._type_combo, 1)
        d_lay.addLayout(type_row)

        # Add custom type button
        self._add_type_btn = QPushButton()
        self._add_type_btn.setObjectName("ghost")
        self._add_type_btn.clicked.connect(self._on_add_custom_type)
        d_lay.addWidget(self._add_type_btn)

        # Separator
        sep2 = QFrame(); sep2.setFrameShape(QFrame.Shape.HLine)
        d_lay.addWidget(sep2)

        # Preset buttons header
        self._preset_hdr = QLabel()
        self._preset_hdr.setObjectName("queue_header")
        d_lay.addWidget(self._preset_hdr)

        # Preset buttons container
        self._preset_container = QWidget()
        self._preset_layout = QVBoxLayout(self._preset_container)
        self._preset_layout.setContentsMargins(0, 0, 0, 0)
        self._preset_layout.setSpacing(5)
        d_lay.addWidget(self._preset_container)

        # Custom name header
        self._custom_hdr = QLabel()
        self._custom_hdr.setObjectName("queue_header")
        d_lay.addWidget(self._custom_hdr)

        # Custom name input + confirm
        custom_row = QHBoxLayout()
        self._custom_input = QLineEdit()
        self._custom_input.returnPressed.connect(self._on_custom_confirm)
        self._custom_confirm_btn = QPushButton()
        self._custom_confirm_btn.setObjectName("save_btn")
        self._custom_confirm_btn.clicked.connect(self._on_custom_confirm)
        custom_row.addWidget(self._custom_input, 1)
        custom_row.addWidget(self._custom_confirm_btn)
        d_lay.addLayout(custom_row)

        # Separator
        sep3 = QFrame(); sep3.setFrameShape(QFrame.Shape.HLine)
        d_lay.addWidget(sep3)

        # Keep + Clear
        self._keep_btn = QPushButton()
        self._keep_btn.setObjectName("keep_btn")
        self._keep_btn.setCheckable(True)
        self._keep_btn.clicked.connect(self._on_keep_toggled)
        d_lay.addWidget(self._keep_btn)

        self._clear_btn = QPushButton()
        self._clear_btn.setObjectName("clear_btn")
        self._clear_btn.clicked.connect(self._on_clear_decision)
        d_lay.addWidget(self._clear_btn)

        # Decision status label
        self._decision_lbl = QLabel()
        self._decision_lbl.setObjectName("success_label")
        self._decision_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        d_lay.addWidget(self._decision_lbl)

        d_lay.addStretch()
        self._inspector_stack.addWidget(detail_scroll)

        return frame

    def _build_bottom_bar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(60)
        bar.setStyleSheet(
            f"QWidget {{ background-color: {PALETTE['bg_raised']}; "
            f"border-top: 1px solid {PALETTE['border']}; }}"
        )
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(8)

        self._output_lbl = QLabel()
        self._output_lbl.setObjectName("hint")
        lay.addWidget(self._output_lbl)

        self._output_edit = QLineEdit(self._default_output_dir)
        self._output_edit.setFixedHeight(32)
        lay.addWidget(self._output_edit, 1)

        self._browse_btn = QPushButton()
        self._browse_btn.setObjectName("secondary")
        self._browse_btn.setFixedHeight(32)
        self._browse_btn.clicked.connect(self._on_browse_output)
        lay.addWidget(self._browse_btn)

        # Vertical separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        sep.setFixedWidth(1)
        lay.addWidget(sep)

        # Submit button — prominently placed next to output folder
        self._submit_btn = QPushButton()
        self._submit_btn.setObjectName("submit_btn")
        self._submit_btn.clicked.connect(self._on_submit)
        lay.addWidget(self._submit_btn)

        self._status_lbl = QLabel()
        self._status_lbl.setObjectName("status_label")
        lay.addWidget(self._status_lbl)

        return bar

    # ──────────────────────────────────────────────────────────────────
    # Tree management
    # ──────────────────────────────────────────────────────────────────

    def _populate_tree(self):
        """Rebuild the entity tree from self._items."""
        self._tree.clear()
        self._tree_item_map.clear()
        self._type_group_nodes.clear()

        for idx, item in enumerate(self._items):
            type_key = item.entity_type.value
            if type_key not in self._type_group_nodes:
                emoji = _TYPE_EMOJI.get(type_key, "•")
                group = QTreeWidgetItem(self._tree)
                group.setText(0, f"{emoji} {item.display_type}")
                group.setData(0, Qt.ItemDataRole.UserRole, None)  # group marker
                group.setExpanded(True)
                self._type_group_nodes[type_key] = group

            leaf = QTreeWidgetItem(self._type_group_nodes[type_key])
            leaf.setData(0, Qt.ItemDataRole.UserRole, idx)
            self._tree_item_map[idx] = leaf
            self._refresh_tree_leaf(idx)

        # Update group counts
        self._refresh_group_counts()

    def _refresh_tree_leaf(self, idx: int):
        """Update a single tree leaf to reflect current decision state."""
        item = self._items[idx]
        leaf = self._tree_item_map.get(idx)
        if not leaf:
            return
        text = item.original_text
        if len(text) > 26:
            text = text[:24] + "…"
        if item.kept:
            leaf.setText(0, f"⊘ {text}")
            leaf.setForeground(0, QBrush(QColor(PALETTE["warning"])))
        elif item.replacement is not None:
            leaf.setText(0, f"✓ {text}")
            leaf.setForeground(0, QBrush(QColor(PALETTE["success"])))
        else:
            leaf.setText(0, f"· {text}")
            leaf.setForeground(0, QBrush(QColor(PALETTE["text_secondary"])))

    def _refresh_group_counts(self):
        """Update entity counts shown on each group node."""
        counts: Dict[str, int] = {}
        decided: Dict[str, int] = {}
        for item in self._items:
            k = item.entity_type.value
            counts[k] = counts.get(k, 0) + 1
            if item.is_decided:
                decided[k] = decided.get(k, 0) + 1
        for type_key, group in self._type_group_nodes.items():
            emoji = _TYPE_EMOJI.get(type_key, "•")
            n = counts.get(type_key, 0)
            d = decided.get(type_key, 0)
            display_type = tr_entity_type(type_key)
            group.setText(0, f"{emoji} {display_type}  {d}/{n}")

    def _on_tree_item_clicked(self, tree_item: QTreeWidgetItem, col: int):
        idx = tree_item.data(0, Qt.ItemDataRole.UserRole)
        if idx is not None:
            self._select_item(idx)

    def _select_item(self, idx: int):
        """Select entity by index: update tree selection, canvas, inspector."""
        if idx < 0 or idx >= len(self._items):
            self._inspector_stack.setCurrentIndex(0)
            self._current_idx = -1
            return
        self._current_idx = idx
        # Sync tree selection
        leaf = self._tree_item_map.get(idx)
        if leaf:
            self._tree.setCurrentItem(leaf)
        # Canvas: re-highlight with selection emphasis, scroll to entity
        self._canvas.highlight_all(selected_idx=idx)
        self._canvas.scroll_to_entity(idx)
        # Inspector
        self._refresh_inspector()

    # ──────────────────────────────────────────────────────────────────
    # Inspector update
    # ──────────────────────────────────────────────────────────────────

    def _refresh_inspector(self):
        idx = self._current_idx
        if idx < 0 or idx >= len(self._items):
            self._inspector_stack.setCurrentIndex(0)
            return
        self._inspector_stack.setCurrentIndex(1)
        item = self._items[idx]

        self._entity_name_lbl.setText(item.original_text)
        self._occ_lbl.setText(tr("lab_occ_count", n=item.occurrences))

        self._rebuild_type_combo(item)
        self._rebuild_presets(item)

        self._keep_btn.blockSignals(True)
        self._keep_btn.setChecked(item.kept)
        self._keep_btn.blockSignals(False)

        self._clear_btn.setEnabled(item.is_decided)

        # Custom input: show if replacement came from custom (not a preset slot)
        current_slot = self._preset_mgr.get_slot_for(item.original_text)
        if item.replacement and item.replacement != current_slot:
            self._custom_input.setText(item.replacement)
        else:
            self._custom_input.clear()

        self._refresh_decision_label()

    def _refresh_decision_label(self):
        if self._current_idx < 0:
            return
        item = self._items[self._current_idx]
        if item.kept:
            self._decision_lbl.setText(tr("review_keep_label"))
            self._decision_lbl.setObjectName("warning_label")
        elif item.replacement:
            self._decision_lbl.setText(f"→ {item.replacement}")
            self._decision_lbl.setObjectName("success_label")
        else:
            self._decision_lbl.setText("")

    def _update_preview(self):
        """Rebuild the bottom preview pane reflecting current decisions."""
        # Collect all replacement ops (only decided items with a replacement)
        ops: List[Tuple[int, int, str]] = []
        for item in self._items:
            if item.replacement is not None:
                for (start, end) in item.full_contexts:
                    ops.append((start, end, item.replacement))
        ops.sort(key=lambda x: x[0])  # ascending by start position

        # Build output string and track replaced span positions
        result: List[str] = []
        highlight_ranges: List[Tuple[int, int]] = []
        prev_end = 0
        output_pos = 0
        for start, end, repl in ops:
            segment = self._full_doc[prev_end:start]
            result.append(segment)
            output_pos += len(segment)
            result.append(repl)
            highlight_ranges.append((output_pos, output_pos + len(repl)))
            output_pos += len(repl)
            prev_end = end
        result.append(self._full_doc[prev_end:])

        preview_text = "".join(result)
        self._preview_view.setPlainText(preview_text)

        # Highlight replaced segments in green
        from PyQt6.QtGui import QBrush, QColor, QTextCharFormat, QTextCursor
        selections = []
        for seg_start, seg_end in highlight_ranges:
            sel = QTextEdit.ExtraSelection()
            cur = QTextCursor(self._preview_view.document())
            cur.setPosition(seg_start)
            cur.setPosition(seg_end, QTextCursor.MoveMode.KeepAnchor)
            fmt = QTextCharFormat()
            # Use theme-aware colors
            from ui.styles import is_dark_theme
            if is_dark_theme():
                fmt.setBackground(QBrush(QColor("#064E3B")))
                fmt.setForeground(QBrush(QColor("#6EE7B7")))
            else:
                fmt.setBackground(QBrush(QColor("#D1FAE5")))
                fmt.setForeground(QBrush(QColor("#065F46")))
            sel.cursor = cur
            sel.format = fmt
            selections.append(sel)
        self._preview_view.setExtraSelections(selections)

    # ──────────────────────────────────────────────────────────────────
    # Type combo + preset rebuilding
    # ──────────────────────────────────────────────────────────────────

    def _rebuild_type_combo(self, item: ReviewItem):
        self._type_combo.blockSignals(True)
        self._type_combo.clear()
        for etype in EntityType:
            if etype == EntityType.CUSTOM:
                continue
            self._type_combo.addItem(tr_entity_type(etype.value), etype)
        for label in CustomTypeManager.all_types():
            self._type_combo.addItem(label, EntityType.CUSTOM)
        if item.custom_type_label:
            ci = self._type_combo.findText(item.custom_type_label)
        else:
            ci = self._type_combo.findData(item.entity_type)
        self._type_combo.setCurrentIndex(max(0, ci))
        self._type_combo.blockSignals(False)

    def _rebuild_presets(self, item: ReviewItem):
        # Clear old buttons
        while self._preset_layout.count():
            child = self._preset_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()

        slots = self._preset_mgr.get_slots(item.entity_type)
        current_slot = self._preset_mgr.get_slot_for(item.original_text)

        row_w = QWidget()
        row_lay = QHBoxLayout(row_w)
        row_lay.setContentsMargins(0, 0, 0, 0)
        row_lay.setSpacing(5)

        for i, slot_label in enumerate(slots):
            if i > 0 and i % 2 == 0:
                row_w = QWidget()
                row_lay = QHBoxLayout(row_w)
                row_lay.setContentsMargins(0, 0, 0, 0)
                row_lay.setSpacing(5)
                self._preset_layout.addWidget(row_w)

            is_shared = self._preset_mgr.is_slot_used(slot_label) and slot_label != current_slot
            btn = QPushButton(slot_label)
            btn.setObjectName("preset_btn_shared" if is_shared else "preset_btn")
            btn.setCheckable(True)
            btn.setChecked(slot_label == current_slot)
            btn.clicked.connect(lambda checked, s=slot_label: self._on_preset_clicked(s))
            row_lay.addWidget(btn)

            if i == 0:
                self._preset_layout.addWidget(row_w)

        if slots:
            row_lay.addStretch()

    # ──────────────────────────────────────────────────────────────────
    # Header + status refresh
    # ──────────────────────────────────────────────────────────────────

    def _refresh_queue_header(self):
        decided = sum(1 for i in self._items if i.is_decided)
        total   = len(self._items)
        self._progress_label.setText(tr("lab_decided_count", done=decided, total=total))

    def _refresh_submit_btn(self):
        decided = sum(1 for i in self._items if i.is_decided)
        total   = len(self._items)
        self._submit_btn.setEnabled(True)
        self._submit_btn.setText(tr("review_apply_n", done=decided, total=total))

    # ──────────────────────────────────────────────────────────────────
    # Decision handlers
    # ──────────────────────────────────────────────────────────────────

    def _on_type_changed(self, _index: int):
        if self._current_idx < 0:
            return
        item = self._items[self._current_idx]
        new_type = self._type_combo.currentData()
        new_custom_label = None
        if new_type == EntityType.CUSTOM:
            new_custom_label = self._type_combo.currentText()
        if new_type is not None and (
            new_type != item.entity_type or
            new_custom_label != item.custom_type_label
        ):
            item.entity_type = new_type
            item.custom_type_label = new_custom_label
            item.replacement = None
            item.kept = False
            self._preset_mgr.free_for_text(item.original_text)
            self._rebuild_presets(item)
            self._refresh_tree_leaf(self._current_idx)
            self._refresh_group_counts()
            self._refresh_queue_header()

    def _on_add_custom_type(self):
        text, ok = QInputDialog.getText(
            self, tr("review_add_type"), tr("review_add_type_prompt")
        )
        if ok and text.strip():
            label = text.strip()
            CustomTypeManager.add_type(label)
            if self._current_idx >= 0:
                item = self._items[self._current_idx]
                item.entity_type = EntityType.CUSTOM
                item.custom_type_label = label
                self._rebuild_type_combo(item)
                self._rebuild_presets(item)
                self._refresh_tree_leaf(self._current_idx)
                self._refresh_group_counts()

    def _on_preset_clicked(self, slot_label: str):
        if self._current_idx < 0:
            return
        item = self._items[self._current_idx]
        if self._preset_mgr.get_slot_for(item.original_text) == slot_label:
            # Toggle off
            self._preset_mgr.free_for_text(item.original_text)
            item.replacement = None
            item.kept = False
        else:
            self._preset_mgr.assign(slot_label, item.original_text)
            item.replacement = slot_label
            item.kept = False
        self._refresh_tree_leaf(self._current_idx)
        self._refresh_group_counts()
        self._rebuild_presets(item)
        self._refresh_queue_header()
        self._refresh_submit_btn()
        self._refresh_decision_label()
        self._canvas.highlight_all(selected_idx=self._current_idx)
        self._update_preview()

    def _on_custom_confirm(self):
        if self._current_idx < 0:
            return
        text = self._custom_input.text().strip()
        if not text:
            return
        item = self._items[self._current_idx]
        old_slot = self._preset_mgr.get_slot_for(item.original_text)
        if old_slot:
            self._preset_mgr.free_for_text(item.original_text)
        item.replacement = text
        item.kept = False
        self._refresh_tree_leaf(self._current_idx)
        self._refresh_group_counts()
        self._rebuild_presets(item)
        self._refresh_queue_header()
        self._refresh_submit_btn()
        self._refresh_decision_label()
        self._canvas.highlight_all(selected_idx=self._current_idx)
        self._update_preview()

    def _on_keep_toggled(self, checked: bool):
        if self._current_idx < 0:
            return
        item = self._items[self._current_idx]
        item.kept = checked
        if checked:
            item.replacement = None
            self._preset_mgr.free_for_text(item.original_text)
            WhitelistManager.add_entries([item.original_text])
        self._refresh_tree_leaf(self._current_idx)
        self._refresh_group_counts()
        self._rebuild_presets(item)
        self._refresh_queue_header()
        self._refresh_submit_btn()
        self._refresh_decision_label()
        self._canvas.highlight_all(selected_idx=self._current_idx)
        self._update_preview()

    def _on_clear_decision(self):
        if self._current_idx < 0:
            return
        item = self._items[self._current_idx]
        old_slot = self._preset_mgr.get_slot_for(item.original_text)
        if old_slot:
            self._preset_mgr.free_for_text(item.original_text)
        item.replacement = None
        item.kept = False
        self._custom_input.clear()
        self._refresh_tree_leaf(self._current_idx)
        self._refresh_group_counts()
        self._rebuild_presets(item)
        self._refresh_queue_header()
        self._refresh_submit_btn()
        self._refresh_decision_label()
        self._clear_btn.setEnabled(False)
        self._canvas.highlight_all(selected_idx=self._current_idx)
        self._update_preview()

    def _on_keep_remaining(self):
        for idx, item in enumerate(self._items):
            if not item.is_decided:
                item.kept = True
                self._refresh_tree_leaf(idx)
                # Persist to whitelist so the entity is skipped in future runs
                WhitelistManager.add_entries([item.original_text])
                self._whitelist.add(item.original_text.lower())
        self._refresh_group_counts()
        self._refresh_queue_header()
        self._refresh_submit_btn()
        # Refresh inspector if current item was affected
        if self._current_idx >= 0:
            self._refresh_inspector()
        self._update_preview()

    def _on_canvas_text_selected(self, text: str) -> None:
        """Auto-fill the add-entity input when user selects text in the canvas."""
        if text:
            self._add_input.setText(text)
            self._add_input.setStyleSheet("")

    def _on_add_entity(self):
        text = self._add_input.text().strip()
        if not text:
            return
        existing_lower = {i.original_text.lower() for i in self._items}
        if text.lower() in existing_lower:
            self._add_input.setStyleSheet(f"border-color: {PALETTE['warning']};")
            QTimer.singleShot(1500, lambda: self._add_input.setStyleSheet(""))
            return
        positions = [
            (m.start(), m.end())
            for m in re.finditer(re.escape(text), self._full_doc, re.IGNORECASE)
        ]
        if not positions:
            self._add_input.setStyleSheet(f"border-color: {PALETTE['error']};")
            QTimer.singleShot(1500, lambda: self._add_input.setStyleSheet(""))
            return

        # ── Solution A: find existing items fully subsumed by the new entity ──
        # An existing item is "subsumed" if at least one of its full_context
        # positions is completely contained within one of the new entity's
        # positions in the document (i.e. same character span).
        subsumed_indices: List[int] = []
        for idx, item in enumerate(self._items):
            for (ns, ne) in positions:               # new entity spans
                for (es, ee) in item.full_contexts:  # existing entity spans
                    if ns <= es and ee <= ne:         # fully contained
                        subsumed_indices.append(idx)
                        break
                else:
                    continue
                break  # already marked, stop checking this item

        # Remove subsumed items (reverse order to preserve indices during removal)
        removed_names: List[str] = []
        for idx in sorted(subsumed_indices, reverse=True):
            removed_names.append(self._items[idx].original_text)
            self._items.pop(idx)

        # Build new ReviewItem and append
        new_item = ReviewItem(
            original_text=text,
            entity_type=EntityType.CUSTOM,
            occurrences=len(positions),
            full_contexts=positions,
            first_position=positions[0][0],
        )
        self._items.append(new_item)

        # Rebuild the entire tree (indices changed after removals)
        self._populate_tree()

        # Select the newly added item (always the last one after append)
        new_idx = len(self._items) - 1
        self._select_item(new_idx)

        self._canvas.highlight_all(selected_idx=self._current_idx)
        self._add_input.clear()
        self._add_input.setStyleSheet("")
        self._refresh_queue_header()
        self._refresh_submit_btn()

        # Toast notification for auto-removed items
        if removed_names:
            from ui.toast import ToastManager
            names_str = "、".join(f'"{n}"' for n in removed_names[:3])
            if len(removed_names) > 3:
                names_str += f" 等{len(removed_names)}项"
            from ui.i18n import tr as _tr
            ToastManager.show(
                _tr("toast_entities_removed", n=len(removed_names), names=names_str),
                kind="info",
                duration=4000,
            )

    def _on_browse_output(self):
        folder = QFileDialog.getExistingDirectory(
            self, tr("dialog_output_title"),
            self._output_edit.text() or str(Path.home())
        )
        if folder:
            self._output_edit.setText(folder)

    def _on_submit(self):
        undecided = [i for i in self._items if not i.is_decided]
        if undecided:
            reply = QMessageBox.question(
                self,
                tr("review_submit_confirm_title"),
                tr("review_submit_confirm_msg", n=len(undecided)),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        mapping: Dict[str, Optional[str]] = {}
        for item in self._items:
            key = item.original_text.lower()
            if item.kept:
                mapping[key] = None
            elif item.replacement is not None:
                mapping[key] = item.replacement
            else:
                mapping[key] = None

        out_dir = self._output_edit.text().strip()
        self._submit_btn.setEnabled(False)
        self._submit_btn.setText(tr("review_processing"))
        self._status_lbl.setText(tr("review_processing"))
        self.file_ready.emit(self._filepath, mapping, out_dir)

    def set_done(self, success: bool):
        """Called by MainWindow after the file has been processed."""
        if success:
            self._status_lbl.setText(tr("review_file_output_done"))
            self._status_lbl.setObjectName("success_label")
        else:
            self._status_lbl.setText(tr("review_file_output_error"))
            self._status_lbl.setObjectName("error_label")
        self._submit_btn.setEnabled(False)

    # ──────────────────────────────────────────────────────────────────
    # Retranslation
    # ──────────────────────────────────────────────────────────────────

    def _initial_texts(self):
        self._keep_remaining_btn.setText(tr("review_keep_all_remaining"))
        self._submit_btn.setText(tr("review_submit"))
        self._add_input.setPlaceholderText(tr("review_add_entity_placeholder"))
        self._add_btn.setText(tr("review_add_entity_btn"))
        self._inspector_empty.setText(tr("lab_inspector_empty"))
        self._type_lbl.setText(tr("review_type_label"))
        self._add_type_btn.setText(tr("review_add_type"))
        self._preset_hdr.setText(tr("review_preset_header"))
        self._custom_hdr.setText(tr("review_custom_label"))
        self._custom_input.setPlaceholderText(tr("review_custom_placeholder"))
        self._custom_confirm_btn.setText(tr("review_confirm_custom"))
        self._keep_btn.setText(tr("review_keep_btn"))
        self._clear_btn.setText(tr("review_clear_decision"))
        self._output_lbl.setText(tr("review_output_folder_label"))
        self._browse_btn.setText(tr("btn_browse"))
        self._orig_lbl.setText(f"  {tr('canvas_original_label')}")
        self._preview_lbl.setText(f"  {tr('canvas_preview_label')}")
        self._refresh_queue_header()
        self._refresh_submit_btn()

    def retranslate(self):
        self._initial_texts()
        self._refresh_group_counts()
        # Re-render inspector in new language (type combo, preset labels, etc.)
        if self._current_idx >= 0:
            self._refresh_inspector()


# ─────────────────────────────────────────────────────────────────────────────
# TabbedReviewPanel
# ─────────────────────────────────────────────────────────────────────────────

class TabbedReviewPanel(QWidget):
    """
    Container widget holding one SingleFileReview tab per file.
    Emits file_ready(filepath, mapping, output_dir) and cancelled().
    """
    file_ready = pyqtSignal(str, dict, str)
    cancelled  = pyqtSignal()

    def __init__(self, results: dict, files, parent=None,
                 placeholder_lang: str = "zh",
                 default_output_dir: str = ""):
        super().__init__(parent)
        self._results            = results
        self._files              = files
        self._placeholder_lang   = placeholder_lang
        self._default_output_dir = default_output_dir
        self._panels: Dict[str, SingleFileReview] = {}
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_header())

        self._tab_widget = QTabWidget()
        root.addWidget(self._tab_widget, 1)

        for file_path in self._files:
            path_str = str(file_path)
            entry = self._results.get(path_str, ([], ""))
            if isinstance(entry, tuple):
                items, full_doc = entry
            else:
                items, full_doc = entry, ""

            panel = SingleFileReview(
                filepath=path_str,
                items=items,
                full_doc=full_doc,
                placeholder_lang=self._placeholder_lang,
                default_output_dir=self._default_output_dir,
            )
            panel.file_ready.connect(self._on_file_ready)
            panel.cancelled.connect(self.cancelled)
            self._panels[path_str] = panel

            tab_name = Path(path_str).name
            if len(tab_name) > 22:
                tab_name = tab_name[:20] + "…"
            self._tab_widget.addTab(panel, tab_name)

    def _build_header(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(40)
        bar.setStyleSheet(
            f"QWidget {{ background-color: {PALETTE['topbar_bg']}; }}"
        )
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(10)

        self._header_lbl = QLabel()
        self._header_lbl.setStyleSheet("color: rgba(255,255,255,0.75); font-size: 13px;")
        lay.addWidget(self._header_lbl)
        lay.addStretch()

        back_btn = QPushButton(tr("review_back"))
        back_btn.setStyleSheet(
            "QPushButton { background: rgba(255,255,255,0.12); color: #FFFFFF; "
            "border: none; border-radius: 6px; padding: 5px 14px; font-size: 13px; } "
            "QPushButton:hover { background: rgba(255,255,255,0.22); }"
        )
        back_btn.clicked.connect(self.cancelled)
        lay.addWidget(back_btn)

        self._update_header()
        return bar

    def _update_header(self):
        total = sum(
            len(v[0]) if isinstance(v, tuple) else len(v)
            for v in self._results.values()
        )
        self._header_lbl.setText(tr("review_header_info", count=total))

    def _on_file_ready(self, filepath: str, mapping: dict, output_dir: str):
        # Mark tab with ⏳
        for i in range(self._tab_widget.count()):
            w = self._tab_widget.widget(i)
            if isinstance(w, SingleFileReview) and w._filepath == filepath:
                name = Path(filepath).name
                if len(name) > 18:
                    name = name[:16] + "…"
                self._tab_widget.setTabText(i, f"⏳ {name}")
                break
        self.file_ready.emit(filepath, mapping, output_dir)

    def set_file_done(self, filepath: str, success: bool):
        panel = self._panels.get(filepath)
        if panel:
            panel.set_done(success)
        for i in range(self._tab_widget.count()):
            w = self._tab_widget.widget(i)
            if isinstance(w, SingleFileReview) and w._filepath == filepath:
                name = Path(filepath).name
                if len(name) > 18:
                    name = name[:16] + "…"
                icon = "✓" if success else "✗"
                self._tab_widget.setTabText(i, f"{icon} {name}")
                break

    def retranslate(self):
        for panel in self._panels.values():
            panel.retranslate()
        self._update_header()
