"""
Main application window — side-nav + stacked-content architecture.
"""
import sys
import os
import subprocess
import logging
from pathlib import Path
from typing import Dict, List, Optional

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QTabWidget, QLabel, QPushButton,
    QCheckBox, QComboBox, QLineEdit, QGroupBox,
    QProgressBar, QFileDialog, QMessageBox,
    QTableWidget, QTableWidgetItem, QHeaderView,
    QAbstractItemView, QFrame, QRadioButton, QButtonGroup,
    QSizePolicy, QScrollArea, QStackedWidget, QGraphicsDropShadowEffect,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QMimeData, QUrl, QSize, QTimer
from PyQt6.QtGui import QDragEnterEvent, QDropEvent, QFont, QIcon, QColor

from core.entities import EntityType, ProcessingConfig, ENTITY_CONFIG
from core.engine import DesensitizationEngine
from core.managers import WhitelistManager
from ui.preset_settings_widget import PresetSettingsWidget
from ui.report_generator import generate_report
from core.recognizers import LEGAL_STOPWORDS
from parsers import get_parser, SUPPORTED_EXTENSIONS
from ui.i18n import tr, set_language, get_language
from ui.audit_widget import AuditWidget
from ui.custom_entities_dialog import CustomEntitiesWidget
from ui.review_panel import ReviewItem, TabbedReviewPanel
from ui.styles import (
    get_stylesheet, toggle_theme, is_dark_theme, PALETTE,
)
from ui.toast import ToastManager
from ui.dashboard_widget import DashboardWidget

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Background worker threads
# ──────────────────────────────────────────────────────────────────────────────

class ProcessingWorker(QThread):
    progress  = pyqtSignal(int, int, str)
    file_done = pyqtSignal(str, list)
    file_error = pyqtSignal(str, str)
    finished  = pyqtSignal(int)

    def __init__(self, files: List[Path], engine: DesensitizationEngine,
                 output_dir: Path, parent=None):
        super().__init__(parent)
        self.files = files
        self.engine = engine
        self.output_dir = output_dir
        self._stop = False

    def stop(self): self._stop = True

    def run(self):
        total_replacements = 0
        for idx, file_path in enumerate(self.files):
            if self._stop:
                break
            self.progress.emit(idx + 1, len(self.files), file_path.name)
            try:
                parser = get_parser(file_path)
                out_path = self.output_dir / file_path.name
                if out_path.resolve() == file_path.resolve():
                    stem = file_path.stem + "_desensitized"
                    out_path = out_path.with_name(stem + file_path.suffix)
                entries = parser.process(file_path, out_path, self.engine)
                total_replacements += len(entries)
                self.file_done.emit(str(file_path), entries)
            except Exception as exc:
                logger.exception("Error processing %s", file_path)
                self.file_error.emit(str(file_path), str(exc))
        self.finished.emit(total_replacements)


class ScanWorker(QThread):
    """Scan files, collect entities — does NOT modify any document."""
    progress = pyqtSignal(int, int, str)
    finished = pyqtSignal(dict)

    def __init__(self, files: List[Path], engine: DesensitizationEngine, parent=None):
        super().__init__(parent)
        self.files = files
        self.engine = engine
        self._stop = False

    def stop(self): self._stop = True

    def run(self):
        results: Dict[str, object] = {}
        for idx, file_path in enumerate(self.files):
            if self._stop:
                break
            self.progress.emit(idx + 1, len(self.files), file_path.name)
            seen: dict = {}
            full_doc = ""
            try:
                parser = get_parser(file_path)
                raw_chunks = list(parser.extract_text_chunks(file_path))
                parts: List[str] = []
                chunk_offsets: List[int] = []
                for text, _loc in raw_chunks:
                    chunk_offsets.append(sum(len(p) for p in parts))
                    parts.append(text)
                    if text and not text.endswith("\n"):
                        parts.append("\n")
                full_doc = "".join(parts)

                for ci, (text, _loc) in enumerate(raw_chunks):
                    chunk_off = chunk_offsets[ci]
                    matches = self.engine.scan_text(text)
                    for match in matches:
                        if not self.engine.config.is_enabled(match.entity_type):
                            continue
                        key = match.text.strip().lower()
                        abs_start = chunk_off + match.start
                        abs_end   = chunk_off + match.end
                        full_ctx  = (abs_start, abs_end)
                        if key in seen:
                            seen[key].occurrences += 1
                            seen[key].full_contexts.append(full_ctx)
                            if len(seen[key].contexts) < 8:
                                ctx = self._make_context(text, match)
                                if ctx:
                                    seen[key].contexts.append(ctx)
                        else:
                            ctx = self._make_context(text, match)
                            seen[key] = ReviewItem(
                                original_text=match.text.strip(),
                                entity_type=match.entity_type,
                                occurrences=1,
                                contexts=[ctx] if ctx else [],
                                full_contexts=[full_ctx],
                                first_position=abs_start,
                            )
            except Exception as exc:
                logger.warning("Scan error %s: %s", file_path, exc)

            items = sorted(seen.values(), key=lambda it: it.first_position)
            results[str(file_path)] = (items, full_doc)
        self.finished.emit(results)

    @staticmethod
    def _make_context(text: str, match) -> str:
        start = max(0, match.start - 40)
        end   = min(len(text), match.end + 40)
        snippet = text[start:end].replace("\n", " ").strip()
        rel_start = match.start - start
        rel_end   = match.end - start
        if 0 <= rel_start < rel_end <= len(snippet):
            return (snippet[:rel_start] + "【" + snippet[rel_start:rel_end]
                    + "】" + snippet[rel_end:])
        return snippet


# ──────────────────────────────────────────────────────────────────────────────
# Restore worker
# ──────────────────────────────────────────────────────────────────────────────

class RestoreWorker(QThread):
    """
    Replaces placeholders in a desensitised file using a JSON mapping.

    Accepts both mapping formats:
      v1.0 flat:       { "[Name-1]": "John Smith" }
      v1.1 positional: { "[Name-1]": { "occurrences": [{"original": ..., "src_range": ...}, ...] } }

    RestoreEngine auto-detects the format and applies occurrence-indexed
    replacement for the positional case, guaranteeing lossless many-to-one
    inversion (e.g. full name + brand name → same placeholder → correct
    originals restored at each position).
    """
    finished = pyqtSignal(bool, str)   # (success, output_path_or_error_msg)

    def __init__(self, file_path: Path,
                 mapping: dict,          # placeholder_to_original (either format)
                 output_path: Path,
                 parent=None):
        super().__init__(parent)
        self.file_path   = file_path
        self.mapping     = mapping
        self.output_path = output_path

    def run(self):
        try:
            from core.engine import RestoreEngine
            engine = RestoreEngine(self.mapping)
            parser = get_parser(self.file_path)
            self.output_path.parent.mkdir(parents=True, exist_ok=True)
            parser.process(self.file_path, self.output_path, engine)
            self.finished.emit(True, str(self.output_path))
        except Exception as exc:
            logger.exception("Restore error: %s", exc)
            self.finished.emit(False, str(exc))


# ──────────────────────────────────────────────────────────────────────────────
# Drop zone widget
# ──────────────────────────────────────────────────────────────────────────────

class DropZone(QFrame):
    files_dropped = pyqtSignal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drop_zone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(90)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label = QLabel()
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setObjectName("status_label")
        layout.addWidget(self._label)
        self.retranslate()

    def retranslate(self):
        self._label.setText(tr("drop_hint"))

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        paths = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_dir():
                for ext in SUPPORTED_EXTENSIONS:
                    paths.extend(p.rglob(f"*{ext}"))
            elif p.suffix.lower() in SUPPORTED_EXTENSIONS:
                paths.append(p)
        if paths:
            self.files_dropped.emit(paths)


class RestoreDropZone(QFrame):
    """Single-file drop zone for the restore mode panel."""
    file_dropped = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("drop_zone")
        self.setAcceptDrops(True)
        self.setMinimumHeight(80)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label = QLabel()
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setObjectName("status_label")
        layout.addWidget(self._label)
        self.retranslate()

    def retranslate(self):
        self._label.setText(tr("restore_drop_hint"))

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
                self.file_dropped.emit(str(p))
                return


# ──────────────────────────────────────────────────────────────────────────────
# Main Window
# ──────────────────────────────────────────────────────────────────────────────

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        self.setWindowTitle(tr("app_title"))
        self.resize(1180, 780)
        self.setMinimumSize(860, 580)
        self.setStyleSheet(get_stylesheet())

        self._files: List[Path] = []
        self._worker: Optional[ProcessingWorker] = None
        self._scan_worker: Optional[ScanWorker] = None
        self._review_panel_ref: Optional[TabbedReviewPanel] = None
        self._output_dir: Optional[Path] = Path.home() / "desensitized_output"
        self._checkboxes: dict = {}
        self._file_row_map: dict = {}
        self._total_replacements = 0
        self._review_workers: List[ProcessingWorker] = []
        self._review_output_dirs: Dict[str, str] = {}
        self._review_position_mappings: Dict[str, dict] = {}   # filepath → position-aware map
        self._restore_worker: Optional[RestoreWorker] = None
        # Dashboard stats
        self._files_processed_count = 0
        self._entity_breakdown: Dict[str, int] = {}

        # Nav button list (indices match content_stack pages)
        self._nav_btns: List[QPushButton] = []
        self._nav_btn_group: Optional[QButtonGroup] = None

        self._build_ui()
        self._refresh_spacy_status()
        self._update_start_button()
        ToastManager.init(self)

    # ──────────────────────────────────────────────────────────────────
    # UI construction
    # ──────────────────────────────────────────────────────────────────

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Side navigation (fixed 72 px wide)
        root.addWidget(self._build_side_nav())

        # Content area — stacked pages
        self._content_stack = QStackedWidget()
        root.addWidget(self._content_stack, 1)

        # Page 0 — Dashboard overview
        self._dashboard = DashboardWidget()
        self._content_stack.addWidget(self._dashboard)

        # Page 1 — File Processing
        #   ├─ mode bar (Desensitize | Restore tabs)
        #   └─ _mode_stack
        #       ├─ [0] desensitize area  (_process_stack: normal | review panel)
        #       └─ [1] restore area
        process_page = QWidget()
        process_lay = QVBoxLayout(process_page)
        process_lay.setContentsMargins(0, 0, 0, 0)
        process_lay.setSpacing(0)
        process_lay.addWidget(self._build_mode_bar())   # mode tab bar

        self._mode_stack = QStackedWidget()
        process_lay.addWidget(self._mode_stack, 1)

        # Mode 0 — Desensitize (inner _process_stack: normal vs review)
        desentize_wrapper = QWidget()
        dw_lay = QVBoxLayout(desentize_wrapper)
        dw_lay.setContentsMargins(0, 0, 0, 0)
        dw_lay.setSpacing(0)
        self._process_stack = QStackedWidget()
        dw_lay.addWidget(self._process_stack)
        normal_page = QWidget()
        norm_lay = QHBoxLayout(normal_page)
        norm_lay.setContentsMargins(16, 16, 16, 16)
        norm_lay.setSpacing(16)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        norm_lay.addWidget(splitter)
        splitter.addWidget(self._build_file_panel())
        splitter.addWidget(self._build_settings_panel())
        splitter.setSizes([620, 380])
        self._process_stack.addWidget(normal_page)
        self._mode_stack.addWidget(desentize_wrapper)

        # Mode 1 — Restore
        self._mode_stack.addWidget(self._build_restore_page())

        self._content_stack.addWidget(process_page)

        # Page 2 — Audit Log
        self._audit_widget = AuditWidget()
        self._content_stack.addWidget(self._audit_widget)

        # Page 3 — Config (Custom Entities + Preset Names in a sub-tab widget)
        self._content_stack.addWidget(self._build_config_page())

        # Set initial text on nav buttons
        self._retranslate_nav()

    # ── Side navigation ────────────────────────────────────────────────

    def _build_side_nav(self) -> QFrame:
        nav = QFrame()
        nav.setObjectName("side_nav")
        nav.setFixedWidth(88)

        lay = QVBoxLayout(nav)
        lay.setContentsMargins(8, 14, 8, 14)
        lay.setSpacing(2)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

        # App logo
        logo = QLabel("🔒")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("font-size: 26px; padding: 4px 0 10px 0;")
        lay.addWidget(logo)

        # Separator
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color: rgba(255,255,255,0.15); max-height: 1px; margin: 4px 0;")
        lay.addWidget(sep)
        lay.addSpacing(6)

        # Nav button group (exclusive)
        self._nav_btn_group = QButtonGroup(self)
        self._nav_btn_group.setExclusive(True)
        self._nav_labels: List[QLabel] = []  # text labels below each icon

        nav_icons = ["🏠", "🗂", "📋", "⚙️"]
        for i, icon in enumerate(nav_icons):
            # Slot widget = button + label stacked vertically
            slot = QWidget()
            slot.setStyleSheet("background: transparent;")
            slot_lay = QVBoxLayout(slot)
            slot_lay.setContentsMargins(0, 0, 0, 0)
            slot_lay.setSpacing(2)
            slot_lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

            btn = QPushButton(icon)
            btn.setObjectName("side_nav_btn")
            btn.setCheckable(True)
            btn.setChecked(i == 0)
            idx = i
            btn.clicked.connect(lambda checked, x=idx: self._switch_to_page(x))
            self._nav_btn_group.addButton(btn, i)
            self._nav_btns.append(btn)

            lbl = QLabel()
            lbl.setObjectName("nav_item_label")
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._nav_labels.append(lbl)

            # Sync label colour with button checked state
            btn.toggled.connect(lambda checked, l=lbl: l.setStyleSheet(
                "QLabel { color: rgba(255,255,255,0.95); font-size: 10px; "
                "font-weight: 600; background: transparent; border: none; }"
                if checked else
                "QLabel { color: rgba(255,255,255,0.45); font-size: 10px; "
                "font-weight: 500; background: transparent; border: none; }"
            ))
            # Initial colour for button 0 (checked)
            if i == 0:
                lbl.setStyleSheet(
                    "QLabel { color: rgba(255,255,255,0.95); font-size: 10px; "
                    "font-weight: 600; background: transparent; border: none; }"
                )

            slot_lay.addWidget(btn, 0, Qt.AlignmentFlag.AlignHCenter)
            slot_lay.addWidget(lbl, 0, Qt.AlignmentFlag.AlignHCenter)
            lay.addWidget(slot, 0, Qt.AlignmentFlag.AlignHCenter)
            lay.addSpacing(4)

        lay.addStretch()

        # Utility: language toggle
        self._lang_btn = QPushButton("🌐")
        self._lang_btn.setObjectName("nav_util_btn")
        self._lang_btn.clicked.connect(self._toggle_language)
        lay.addWidget(self._lang_btn, 0, Qt.AlignmentFlag.AlignHCenter)
        lay.addSpacing(4)

        # Utility: dark mode toggle
        self._dark_btn = QPushButton("🌙")
        self._dark_btn.setObjectName("nav_util_btn")
        self._dark_btn.clicked.connect(self._toggle_dark_mode)
        lay.addWidget(self._dark_btn, 0, Qt.AlignmentFlag.AlignHCenter)

        return nav

    def _switch_to_page(self, idx: int):
        self._content_stack.setCurrentIndex(idx)
        # Keep nav btn group in sync (in case called programmatically)
        btn = self._nav_btn_group.button(idx)
        if btn and not btn.isChecked():
            btn.setChecked(True)

    # ── Files page mode bar (Desensitize / Restore) ────────────────────

    def _build_mode_bar(self) -> QFrame:
        bar = QFrame()
        bar.setFixedHeight(44)
        bar.setStyleSheet(
            f"QFrame {{ background-color: {PALETTE['bg_surface']}; "
            f"border-bottom: 1px solid {PALETTE['border']}; }}"
        )
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(12, 0, 12, 0)
        lay.setSpacing(0)

        self._mode_btn_group = QButtonGroup(self)
        self._mode_btn_group.setExclusive(True)

        self._desensitize_mode_btn = QPushButton()
        self._desensitize_mode_btn.setObjectName("mode_tab_btn")
        self._desensitize_mode_btn.setCheckable(True)
        self._desensitize_mode_btn.setChecked(True)
        self._desensitize_mode_btn.clicked.connect(lambda: self._switch_file_mode(0))

        self._restore_mode_btn = QPushButton()
        self._restore_mode_btn.setObjectName("mode_tab_btn")
        self._restore_mode_btn.setCheckable(True)
        self._restore_mode_btn.clicked.connect(lambda: self._switch_file_mode(1))

        self._mode_btn_group.addButton(self._desensitize_mode_btn, 0)
        self._mode_btn_group.addButton(self._restore_mode_btn, 1)

        lay.addWidget(self._desensitize_mode_btn)
        lay.addSpacing(4)
        lay.addWidget(self._restore_mode_btn)
        lay.addStretch()
        return bar

    def _switch_file_mode(self, idx: int):
        self._mode_stack.setCurrentIndex(idx)
        btn = self._mode_btn_group.button(idx)
        if btn and not btn.isChecked():
            btn.setChecked(True)

    # ── Restore page ────────────────────────────────────────────────────

    def _build_restore_page(self) -> QScrollArea:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        page = QWidget()
        scroll.setWidget(page)
        lay = QVBoxLayout(page)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(14)

        # Title + subtitle
        self._restore_title_lbl = QLabel()
        self._restore_title_lbl.setObjectName("section_title")
        lay.addWidget(self._restore_title_lbl)

        self._restore_sub_lbl = QLabel()
        self._restore_sub_lbl.setObjectName("status_label")
        self._restore_sub_lbl.setWordWrap(True)
        lay.addWidget(self._restore_sub_lbl)

        # Mapping format info box
        self._restore_format_lbl = QLabel()
        self._restore_format_lbl.setObjectName("hint")
        self._restore_format_lbl.setWordWrap(True)
        self._restore_format_lbl.setStyleSheet(
            f"QLabel {{ background: {PALETTE['accent_light']}; "
            f"border: 1px solid {PALETTE['border']}; border-radius: 6px; "
            f"padding: 8px 12px; color: {PALETTE['text_secondary']}; font-size: 12px; }}"
        )
        lay.addWidget(self._restore_format_lbl)

        lay.addSpacing(4)

        # Drop zone
        self._restore_drop = RestoreDropZone()
        self._restore_drop.file_dropped.connect(self._on_restore_file_dropped)
        lay.addWidget(self._restore_drop)

        # Desensitized file row
        file_row = QHBoxLayout()
        self._restore_file_lbl = QLabel()
        self._restore_file_lbl.setFixedWidth(130)
        self._restore_file_edit = QLineEdit()
        self._restore_file_edit.setReadOnly(True)
        self._restore_file_edit.setPlaceholderText("…")
        self._restore_file_btn = QPushButton()
        self._restore_file_btn.setObjectName("secondary")
        self._restore_file_btn.setFixedWidth(80)
        self._restore_file_btn.clicked.connect(self._on_browse_restore_file)
        file_row.addWidget(self._restore_file_lbl)
        file_row.addWidget(self._restore_file_edit, 1)
        file_row.addWidget(self._restore_file_btn)
        lay.addLayout(file_row)

        # Mapping file row
        map_row = QHBoxLayout()
        self._restore_map_lbl = QLabel()
        self._restore_map_lbl.setFixedWidth(130)
        self._restore_map_edit = QLineEdit()
        self._restore_map_edit.setReadOnly(True)
        self._restore_map_edit.setPlaceholderText("…")
        self._restore_map_btn = QPushButton()
        self._restore_map_btn.setObjectName("secondary")
        self._restore_map_btn.setFixedWidth(80)
        self._restore_map_btn.clicked.connect(self._on_browse_restore_mapping)
        map_row.addWidget(self._restore_map_lbl)
        map_row.addWidget(self._restore_map_edit, 1)
        map_row.addWidget(self._restore_map_btn)
        lay.addLayout(map_row)

        # Output folder row
        out_row = QHBoxLayout()
        self._restore_out_lbl = QLabel()
        self._restore_out_lbl.setFixedWidth(130)
        self._restore_out_edit = QLineEdit(str(Path.home() / "restored_output"))
        self._restore_out_btn = QPushButton()
        self._restore_out_btn.setObjectName("secondary")
        self._restore_out_btn.setFixedWidth(80)
        self._restore_out_btn.clicked.connect(self._on_browse_restore_output)
        out_row.addWidget(self._restore_out_lbl)
        out_row.addWidget(self._restore_out_edit, 1)
        out_row.addWidget(self._restore_out_btn)
        lay.addLayout(out_row)

        lay.addStretch()

        # Status label + start button
        self._restore_status_lbl = QLabel()
        self._restore_status_lbl.setObjectName("status_label")
        self._restore_status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._restore_status_lbl.setWordWrap(True)
        lay.addWidget(self._restore_status_lbl)

        self._restore_start_btn = QPushButton()
        self._restore_start_btn.setObjectName("start_btn")
        self._restore_start_btn.clicked.connect(self._on_restore_start)
        lay.addWidget(self._restore_start_btn)

        self._refresh_restore_texts()
        return scroll

    # ── Config page (merged Custom Entities + Preset Names) ────────────

    def _build_config_page(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(0)

        self._config_tabs = QTabWidget()
        fx = QGraphicsDropShadowEffect(self._config_tabs)
        fx.setBlurRadius(20)
        fx.setColor(QColor(0, 0, 0, 18))
        fx.setOffset(0, 4)
        self._config_tabs.setGraphicsEffect(fx)

        self._custom_widget = CustomEntitiesWidget()
        self._custom_widget.entities_changed.connect(self._on_custom_entities_changed)
        self._config_tabs.addTab(self._custom_widget, "")

        self._preset_widget = PresetSettingsWidget()
        self._config_tabs.addTab(self._preset_widget, "")

        lay.addWidget(self._config_tabs)
        return page

    # ── File panel (left of process page) ─────────────────────────────

    def _build_file_panel(self) -> QWidget:
        # Outer widget sits on page bg; card gives the white/elevated look
        outer = QWidget()
        outer_lay = QVBoxLayout(outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        card = QFrame()
        card.setObjectName("stat_card")
        fx = QGraphicsDropShadowEffect(card)
        fx.setBlurRadius(20)
        fx.setColor(QColor(0, 0, 0, 18))
        fx.setOffset(0, 4)
        card.setGraphicsEffect(fx)
        outer_lay.addWidget(card)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(10)

        self._drop_zone = DropZone()
        self._drop_zone.files_dropped.connect(self._add_files)
        layout.addWidget(self._drop_zone)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self._btn_add_files = QPushButton()
        self._btn_add_files.setObjectName("secondary")
        self._btn_add_files.clicked.connect(self._on_browse_files)

        self._btn_add_folder = QPushButton()
        self._btn_add_folder.setObjectName("secondary")
        self._btn_add_folder.clicked.connect(self._on_browse_folder)

        self._btn_remove = QPushButton()
        self._btn_remove.setObjectName("secondary")
        self._btn_remove.clicked.connect(self._remove_selected)

        self._btn_clear = QPushButton()
        self._btn_clear.setObjectName("danger")
        self._btn_clear.clicked.connect(self._clear_files)

        for btn in (self._btn_add_files, self._btn_add_folder, self._btn_remove, self._btn_clear):
            toolbar.addWidget(btn)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        self._file_table = QTableWidget()
        self._file_table.setColumnCount(4)
        self._file_table.setAlternatingRowColors(True)
        self._file_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._file_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._file_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._file_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self._file_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self._file_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self._file_table.verticalHeader().setVisible(False)
        self._file_table.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(self._file_table)
        return outer

    # ── Settings panel (right of process page) ─────────────────────────

    def _build_settings_panel(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)

        panel = QWidget()
        scroll.setWidget(panel)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(16)

        # Entity types
        self._entity_group = QGroupBox()
        entity_layout = QVBoxLayout(self._entity_group)
        entity_layout.setSpacing(6)
        self._checkboxes = {}
        for etype, cfg in ENTITY_CONFIG.items():
            cb = QCheckBox()
            cb.setChecked(cfg["default_enabled"])
            cb.stateChanged.connect(self._update_start_button)
            self._checkboxes[etype] = cb
            entity_layout.addWidget(cb)

        select_row = QHBoxLayout()
        self._btn_select_all = QPushButton()
        self._btn_select_all.setObjectName("secondary")
        self._btn_select_all.clicked.connect(lambda: self._toggle_all_checkboxes(True))
        self._btn_deselect_all = QPushButton()
        self._btn_deselect_all.setObjectName("secondary")
        self._btn_deselect_all.clicked.connect(lambda: self._toggle_all_checkboxes(False))
        select_row.addWidget(self._btn_select_all)
        select_row.addWidget(self._btn_deselect_all)
        select_row.addStretch()
        entity_layout.addLayout(select_row)
        layout.addWidget(self._entity_group)

        # Output folder
        self._output_group = QGroupBox()
        output_layout = QVBoxLayout(self._output_group)
        self._output_label = QLabel()
        self._output_label.setObjectName("status_label")
        output_row = QHBoxLayout()
        self._output_edit = QLineEdit(str(self._output_dir))
        self._output_edit.textChanged.connect(self._on_output_changed)
        self._btn_browse_out = QPushButton()
        self._btn_browse_out.setObjectName("secondary")
        self._btn_browse_out.clicked.connect(self._on_browse_output)
        output_row.addWidget(self._output_edit)
        output_row.addWidget(self._btn_browse_out)
        output_layout.addWidget(self._output_label)
        output_layout.addLayout(output_row)
        layout.addWidget(self._output_group)

        # Placeholder language
        self._ph_group = QGroupBox()
        ph_layout = QHBoxLayout(self._ph_group)
        self._ph_label = QLabel()
        self._rb_zh = QRadioButton()
        self._rb_en = QRadioButton()
        self._rb_zh.setChecked(True)
        ph_layout.addWidget(self._ph_label)
        ph_layout.addWidget(self._rb_zh)
        ph_layout.addWidget(self._rb_en)
        ph_layout.addStretch()
        layout.addWidget(self._ph_group)

        # spaCy status
        self._spacy_group = QGroupBox()
        spacy_layout = QVBoxLayout(self._spacy_group)
        self._spacy_status_label = QLabel()
        self._spacy_status_label.setWordWrap(True)
        self._spacy_status_label.setObjectName("status_label")
        self._btn_install_models = QPushButton()
        self._btn_install_models.setObjectName("secondary")
        self._btn_install_models.clicked.connect(self._install_models)
        spacy_layout.addWidget(self._spacy_status_label)
        spacy_layout.addWidget(self._btn_install_models)
        layout.addWidget(self._spacy_group)

        layout.addStretch()

        # Progress
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        layout.addWidget(self._progress_bar)

        self._progress_label = QLabel()
        self._progress_label.setObjectName("status_label")
        self._progress_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._progress_label)

        # Action buttons
        btn_row = QHBoxLayout()
        self._review_btn = QPushButton()
        self._review_btn.setObjectName("review_btn")
        self._review_btn.clicked.connect(self._on_review_mode)
        self._start_btn = QPushButton()
        self._start_btn.setObjectName("start_btn")
        self._start_btn.clicked.connect(self._on_start)
        self._stop_btn = QPushButton()
        self._stop_btn.setObjectName("danger")
        self._stop_btn.setVisible(False)
        self._stop_btn.clicked.connect(self._on_stop)
        btn_row.addStretch()
        btn_row.addWidget(self._review_btn)
        btn_row.addWidget(self._stop_btn)
        btn_row.addWidget(self._start_btn)
        layout.addLayout(btn_row)

        self._refresh_settings_texts()
        return scroll

    # ──────────────────────────────────────────────────────────────────
    # Retranslation
    # ──────────────────────────────────────────────────────────────────

    def _retranslate_nav(self):
        """Set tooltips and text labels on side nav buttons."""
        labels = [
            tr("nav_dashboard"),
            tr("nav_process"),
            tr("nav_audit"),
            tr("nav_config"),
        ]
        for btn, label, nav_lbl in zip(self._nav_btns, labels, self._nav_labels):
            btn.setToolTip(label)
            nav_lbl.setText(label)
        self._lang_btn.setToolTip(tr("nav_lang_tooltip"))
        is_dark = is_dark_theme()
        self._dark_btn.setText("☀️" if is_dark else "🌙")
        self._dark_btn.setToolTip(tr("nav_light_mode") if is_dark else tr("nav_dark_mode"))

    def _retranslate_all(self):
        self.setWindowTitle(tr("app_title"))
        self._retranslate_nav()
        self._drop_zone.retranslate()
        self._refresh_file_table_headers()
        self._refresh_settings_texts()
        self._refresh_spacy_status()
        self._audit_widget.retranslate()
        self._custom_widget.retranslate()
        self._preset_widget.retranslate()
        self._dashboard.retranslate()
        self._config_tabs.setTabText(0, tr("config_tab_custom"))
        self._config_tabs.setTabText(1, tr("config_tab_preset"))
        self._update_progress_label(None, None)
        if self._review_panel_ref is not None:
            self._review_panel_ref.retranslate()
        self._update_file_table_statuses()
        self._refresh_restore_texts()

    def _refresh_file_table_headers(self):
        self._file_table.setHorizontalHeaderLabels([
            tr("col_filename"), tr("col_type"), tr("col_size"), tr("col_status"),
        ])

    def _refresh_settings_texts(self):
        self._btn_add_files.setText(tr("btn_add_files"))
        self._btn_add_folder.setText(tr("btn_add_folder"))
        self._btn_remove.setText(tr("btn_remove"))
        self._btn_clear.setText(tr("btn_clear_all"))
        self._btn_select_all.setText("✓ All" if get_language() == "en" else "✓ 全选")
        self._btn_deselect_all.setText("✗ None" if get_language() == "en" else "✗ 取消")
        self._review_btn.setText(tr("btn_review_mode"))
        self._start_btn.setText(tr("btn_start"))
        self._stop_btn.setText(tr("btn_stop"))
        self._btn_browse_out.setText(tr("btn_browse"))
        self._btn_install_models.setText(tr("btn_install_models"))
        self._entity_group.setTitle(tr("section_entity_types"))
        self._output_group.setTitle(tr("section_output"))
        self._ph_group.setTitle(tr("label_placeholder_lang"))
        self._spacy_group.setTitle(tr("section_spacy"))
        lang = get_language()
        for etype, cb in self._checkboxes.items():
            key = f"{lang}_display"
            cb.setText(ENTITY_CONFIG[etype].get(key, ENTITY_CONFIG[etype]["zh_display"]))
        self._output_label.setText(tr("label_output_folder"))
        self._rb_zh.setText(tr("placeholder_lang_zh"))
        self._rb_en.setText(tr("placeholder_lang_en"))
        self._refresh_file_table_headers()
        self._update_file_table_statuses()
        self._progress_label.setText(tr("progress_idle"))

    # ──────────────────────────────────────────────────────────────────
    # Language / theme toggle
    # ──────────────────────────────────────────────────────────────────

    def _toggle_language(self):
        new_lang = "en" if get_language() == "zh" else "zh"
        set_language(new_lang)
        self._retranslate_all()

    def _toggle_dark_mode(self):
        is_dark = toggle_theme()
        self.setStyleSheet(get_stylesheet())
        self._dark_btn.setText("☀️" if is_dark else "🌙")
        self._dark_btn.setToolTip(
            tr("nav_light_mode") if is_dark else tr("nav_dark_mode")
        )

    # ──────────────────────────────────────────────────────────────────
    # File management
    # ──────────────────────────────────────────────────────────────────

    def _on_browse_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, tr("dialog_add_files_title"), str(Path.home()),
            tr("dialog_add_files_filter"),
        )
        if paths:
            self._add_files([Path(p) for p in paths])

    def _on_browse_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self, tr("dialog_add_files_title"), str(Path.home())
        )
        if folder:
            new_files = []
            for ext in SUPPORTED_EXTENSIONS:
                new_files.extend(Path(folder).rglob(f"*{ext}"))
            self._add_files(new_files)

    def _add_files(self, paths: List[Path]):
        existing = {str(f) for f in self._files}
        new_files = [p for p in paths if str(p) not in existing and p.is_file()]
        if not new_files:
            return
        for p in new_files:
            self._files.append(p)
            self._add_file_row(p)
        self._update_start_button()

    def _add_file_row(self, path: Path):
        row = self._file_table.rowCount()
        self._file_table.insertRow(row)
        self._file_row_map[str(path)] = row
        size_bytes = path.stat().st_size
        if size_bytes < 1024:
            size_str = f"{size_bytes} B"
        elif size_bytes < 1024 ** 2:
            size_str = f"{size_bytes / 1024:.1f} KB"
        else:
            size_str = f"{size_bytes / 1024**2:.1f} MB"
        items = [
            QTableWidgetItem(path.name),
            QTableWidgetItem(path.suffix.upper().lstrip(".")),
            QTableWidgetItem(size_str),
        ]
        status_item = QTableWidgetItem(tr("status_pending"))
        status_item.setData(Qt.ItemDataRole.UserRole, "status_pending")
        items.append(status_item)
        for col, item in enumerate(items):
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self._file_table.setItem(row, col, item)

    def _remove_selected(self):
        selected_rows = sorted(
            {idx.row() for idx in self._file_table.selectedIndexes()},
            reverse=True,
        )
        for row in selected_rows:
            path = self._files.pop(row)
            self._file_table.removeRow(row)
            self._file_row_map.pop(str(path), None)
        self._file_row_map = {str(p): i for i, p in enumerate(self._files)}
        self._update_start_button()

    def _clear_files(self):
        self._files.clear()
        self._file_table.setRowCount(0)
        self._file_row_map.clear()
        self._update_start_button()

    def _set_file_status(self, path_str: str, status_key: str,
                         color: Optional[str] = None, tooltip: str = ""):
        row = self._file_row_map.get(path_str)
        if row is None:
            return
        item = self._file_table.item(row, 3)
        if item:
            item.setText(tr(status_key))
            item.setData(Qt.ItemDataRole.UserRole, status_key)
            if color:
                item.setForeground(QColor(color))
            if tooltip:
                item.setToolTip(tooltip)

    def _update_file_table_statuses(self):
        for row in range(self._file_table.rowCount()):
            item = self._file_table.item(row, 3)
            if item:
                key = item.data(Qt.ItemDataRole.UserRole)
                if key:
                    item.setText(tr(key))

    # ──────────────────────────────────────────────────────────────────
    # Output folder
    # ──────────────────────────────────────────────────────────────────

    def _on_browse_output(self):
        folder = QFileDialog.getExistingDirectory(
            self, tr("dialog_output_title"), str(self._output_dir or Path.home())
        )
        if folder:
            self._output_edit.setText(folder)
            self._output_dir = Path(folder)

    def _on_output_changed(self, text: str):
        self._output_dir = Path(text) if text else None

    # ──────────────────────────────────────────────────────────────────
    # spaCy model helpers
    # ──────────────────────────────────────────────────────────────────

    def _refresh_spacy_status(self):
        import sys as _sys
        is_frozen = getattr(_sys, "frozen", False) and hasattr(_sys, "_MEIPASS")
        try:
            from core.recognizers import SpacyRecognizer
            available = SpacyRecognizer().available
        except Exception:
            available = False
        if available:
            self._spacy_status_label.setObjectName("success_label")
            self._spacy_status_label.setText(tr("spacy_installed"))
            self._btn_install_models.setVisible(False)
        elif is_frozen:
            # Running as packaged exe – models should be bundled; install is impossible
            self._spacy_status_label.setObjectName("warning_label")
            self._spacy_status_label.setText(
                "⚠ AI models not found in package. Please re-download the latest release."
                if get_language() == "en"
                else "⚠ 未找到内置AI模型，请重新下载最新版本。"
            )
            self._btn_install_models.setVisible(False)
        else:
            self._spacy_status_label.setObjectName("warning_label")
            self._spacy_status_label.setText(tr("spacy_missing"))
            self._btn_install_models.setVisible(True)

    def _install_models(self):
        reply = QMessageBox.question(
            self, tr("dialog_install_title"), tr("dialog_install_msg"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        try:
            for model in ("zh_core_web_md", "en_core_web_md"):
                subprocess.run([sys.executable, "-m", "spacy", "download", model], check=True)
            QMessageBox.information(
                self, tr("dialog_install_title"),
                "✓ Models installed successfully.\nRestart the app to activate."
                if get_language() == "en"
                else "✓ 模型安装成功，请重启程序以生效。"
            )
            self._refresh_spacy_status()
        except Exception as exc:
            QMessageBox.critical(self, tr("dialog_error_title"), str(exc))

    # ──────────────────────────────────────────────────────────────────
    # Processing
    # ──────────────────────────────────────────────────────────────────

    def _update_start_button(self):
        can_start = bool(self._files) and any(
            cb.isChecked() for cb in self._checkboxes.values()
        )
        idle = self._worker is None and self._scan_worker is None
        self._start_btn.setEnabled(can_start and idle)
        if hasattr(self, "_review_btn"):
            self._review_btn.setEnabled(can_start and idle)

    def _toggle_all_checkboxes(self, state: bool):
        for cb in self._checkboxes.values():
            cb.setChecked(state)

    def _build_config(self) -> ProcessingConfig:
        enabled = {etype for etype, cb in self._checkboxes.items() if cb.isChecked()}
        ph_lang = "en" if self._rb_en.isChecked() else "zh"
        custom_entries = self._custom_widget.get_entries()
        whitelist = WhitelistManager.load()
        return ProcessingConfig(
            enabled_types=enabled,
            output_dir=str(self._output_dir),
            placeholder_lang=ph_lang,
            custom_entities=custom_entries,
            whitelist=whitelist,
        )

    def _on_start(self):
        if not self._files:
            QMessageBox.information(self, tr("dialog_warn_title"), tr("dialog_no_files"))
            return
        if not any(cb.isChecked() for cb in self._checkboxes.values()):
            QMessageBox.information(self, tr("dialog_warn_title"), tr("dialog_no_types"))
            return
        output_dir = self._output_dir or Path.home() / "desensitized_output"
        output_dir.mkdir(parents=True, exist_ok=True)
        config = self._build_config()
        engine = DesensitizationEngine(config)
        self._total_replacements = 0
        self._progress_bar.setValue(0)
        self._progress_bar.setMaximum(len(self._files))
        self._start_btn.setVisible(False)
        self._review_btn.setVisible(False)
        self._stop_btn.setVisible(True)
        self._worker = ProcessingWorker(list(self._files), engine, output_dir)
        self._worker.progress.connect(self._on_progress)
        self._worker.file_done.connect(self._on_file_done)
        self._worker.file_error.connect(self._on_file_error)
        self._worker.finished.connect(self._on_all_done)
        self._worker.start()

    def _on_stop(self):
        if self._worker:
            self._worker.stop()
        if self._scan_worker:
            self._scan_worker.stop()
            self._scan_worker = None
        self._progress_label.setText(tr("progress_stopped"))
        self._stop_btn.setVisible(False)
        self._start_btn.setVisible(True)
        self._review_btn.setVisible(True)
        self._worker = None
        self._update_start_button()

    # ──────────────────────────────────────────────────────────────────
    # Review Mode
    # ──────────────────────────────────────────────────────────────────

    def _wrap_placeholder(self, text: str) -> str:
        if self._rb_en.isChecked():
            return f"[{text}]"
        return f"【{text}】"

    def _on_review_mode(self):
        if not self._files:
            QMessageBox.information(self, tr("dialog_warn_title"), tr("dialog_no_files"))
            return
        if not any(cb.isChecked() for cb in self._checkboxes.values()):
            QMessageBox.information(self, tr("dialog_warn_title"), tr("dialog_no_types"))
            return
        config = self._build_config()
        engine = DesensitizationEngine(config)
        self._start_btn.setEnabled(False)
        self._review_btn.setEnabled(False)
        self._stop_btn.setVisible(True)
        self._progress_bar.setValue(0)
        self._progress_bar.setMaximum(len(self._files))
        self._progress_label.setText(
            tr("scan_progress", current=0, total=len(self._files), name="")
        )
        self._scan_worker = ScanWorker(list(self._files), engine)
        self._scan_worker.progress.connect(self._on_scan_progress)
        self._scan_worker.finished.connect(
            lambda results, eng=engine: self._on_scan_done(results, eng)
        )
        self._scan_worker.start()

    def _on_scan_progress(self, current: int, total: int, name: str):
        self._progress_bar.setValue(current)
        self._progress_label.setText(
            tr("scan_progress", current=current, total=total, name=name)
        )

    def _on_scan_done(self, results: dict, engine: DesensitizationEngine):
        self._scan_worker = None
        self._stop_btn.setVisible(False)
        self._start_btn.setVisible(True)
        self._review_btn.setVisible(True)
        self._progress_bar.setValue(0)

        def _entity_count(entry):
            if isinstance(entry, tuple):
                return len(entry[0])
            return len(entry)

        total_entities = sum(_entity_count(v) for v in results.values())
        if total_entities == 0:
            self._progress_label.setText(tr("scan_no_entities"))
            self._update_start_button()
            return

        self._progress_label.setText(tr("scan_done", count=total_entities))
        self._scan_engine = engine

        ph_lang = "en" if self._rb_en.isChecked() else "zh"
        default_out = str(self._output_dir) if self._output_dir else ""
        review_panel = TabbedReviewPanel(
            results, list(self._files), parent=self,
            placeholder_lang=ph_lang,
            default_output_dir=default_out,
        )
        review_panel.file_ready.connect(self._on_review_file_ready)
        review_panel.cancelled.connect(self._on_review_cancelled)

        if self._process_stack.count() > 1:
            old = self._process_stack.widget(1)
            self._process_stack.removeWidget(old)
            old.deleteLater()
        self._process_stack.insertWidget(1, review_panel)
        self._process_stack.setCurrentIndex(1)
        self._review_panel_ref = review_panel

    def _on_review_file_ready(self, filepath: str, mapping: dict, output_dir_str: str):
        wrapped_mapping = {}
        for orig_lower, repl in mapping.items():
            if repl is not None:
                wrapped_mapping[orig_lower] = self._wrap_placeholder(repl)
            else:
                wrapped_mapping[orig_lower] = None

        # Build position-aware mapping from ReviewItem.full_contexts
        # (must be done here while _review_panel_ref still holds the panel)
        self._review_position_mappings[filepath] = \
            self._build_position_mapping(filepath, wrapped_mapping)

        config = self._build_config()
        engine = DesensitizationEngine(config)
        engine.set_approved_mapping(wrapped_mapping)

        if output_dir_str and output_dir_str.strip():
            output_dir = Path(output_dir_str)
        else:
            output_dir = self._output_dir or Path.home() / "desensitized_output"
        output_dir.mkdir(parents=True, exist_ok=True)
        self._review_output_dirs[filepath] = str(output_dir)

        self._set_file_status(filepath, "status_processing", "#FA8C16")

        worker = ProcessingWorker([Path(filepath)], engine, output_dir)
        worker.file_done.connect(self._on_file_done)
        worker.file_error.connect(self._on_file_error)
        worker.finished.connect(
            lambda total, w=worker, fp=filepath: self._on_review_single_done(w, fp)
        )
        self._review_workers.append(worker)
        worker.start()

    def _build_position_mapping(
        self, filepath: str, wrapped_mapping: Dict[str, Optional[str]]
    ) -> dict:
        """
        Build a position-aware mapping for *filepath* using ReviewItem data.

        Returns
        -------
        dict
            ``{ wrapped_placeholder: { "occurrences": [{"original": ...,
            "src_range": [start, end]}, ...] } }``
            where occurrences are sorted by document position (ascending).

        The positional format lets RestoreEngine perform occurrence-indexed
        replacement — essential when multiple originals share the same
        placeholder (e.g. full company name and brand name both → "[Org-1]").
        """
        if self._review_panel_ref is None:
            return {}
        panel = self._review_panel_ref._panels.get(filepath)
        if panel is None:
            return {}

        # orig_lower → wrapped_placeholder (keep only decided/non-None entries)
        orig_to_ph: Dict[str, str] = {
            orig: ph
            for orig, ph in wrapped_mapping.items()
            if ph is not None
        }

        # Collect all (src_start, src_end, original_text) per placeholder
        ph_occs: Dict[str, List] = {}
        for item in panel._items:
            ph = orig_to_ph.get(item.original_text.lower())
            if ph is None:
                continue
            if ph not in ph_occs:
                ph_occs[ph] = []
            for (start, end) in item.full_contexts:
                ph_occs[ph].append((start, end, item.original_text))

        # Resolve overlaps and sort each group by position, then serialise.
        #
        # When multiple review items are assigned the same placeholder and their
        # source ranges overlap (e.g. "InsureMO" ⊆ "InsureMO Corporation Pte. Ltd."
        # both mapped to "[Company A]"), _process_with_approved keeps only ONE
        # placeholder per overlapping group — the longest span wins, because
        # CustomEntityRecognizer gives every match confidence=1.0 and
        # _resolve_overlaps breaks ties by span length.
        #
        # Without mirroring that resolution here, the occurrence list is inflated
        # by phantom duplicates, shifting every subsequent restore by N positions.
        result: dict = {}
        for ph, occs in ph_occs.items():
            deduped = self._resolve_context_overlaps(occs)
            deduped.sort(key=lambda x: x[0])
            result[ph] = {
                "occurrences": [
                    {"original": orig, "src_range": [s, e]}
                    for s, e, orig in deduped
                ]
            }
        return result

    @staticmethod
    def _resolve_context_overlaps(
        occs: List,          # List[Tuple[int, int, str]]
    ) -> List:
        """
        Remove overlapping (start, end, text) tuples, keeping the longest span
        when two ranges intersect.  Mirrors the tie-breaking rule of
        DesensitizationEngine._resolve_overlaps (confidence is equal for all
        CustomEntityRecognizer matches, so span length is the deciding factor).
        """
        # Longest span first so it always wins the overlap check
        sorted_occs = sorted(occs, key=lambda x: x[1] - x[0], reverse=True)
        kept: List = []
        for candidate in sorted_occs:
            cs, ce, _ = candidate
            # Keep this candidate only if it does not overlap any already-kept entry
            if not any(not (ce <= ks or cs >= ke) for ks, ke, _ in kept):
                kept.append(candidate)
        return kept

    def _on_review_single_done(self, worker: ProcessingWorker, filepath: str = ""):
        if worker in self._review_workers:
            self._review_workers.remove(worker)
        if filepath and self._review_panel_ref is not None:
            self._review_panel_ref.set_file_done(filepath, success=True)
        self._custom_widget.reload_whitelist()

    def _on_review_cancelled(self):
        self._process_stack.setCurrentIndex(0)
        self._review_panel_ref = None
        self._update_start_button()

    def _on_progress(self, current: int, total: int, name: str):
        self._progress_bar.setValue(current - 1)
        self._progress_label.setText(
            tr("progress_running", current=current, total=total, name=name)
        )
        if self._files:
            idx = current - 1
            if 0 <= idx < len(self._files):
                self._set_file_status(str(self._files[idx]), "status_processing", "#FA8C16")

    def _on_file_done(self, path_str: str, entries: list):
        self._set_file_status(path_str, "status_done", "#52C41A")
        self._total_replacements += len(entries)
        self._files_processed_count += 1
        if entries:
            self._audit_widget.add_entries(entries)
            for e in entries:
                k = e.entity_type.value
                self._entity_breakdown[k] = self._entity_breakdown.get(k, 0) + 1
            self._update_dashboard()
            out_dir_str = self._review_output_dirs.get(path_str) or str(
                self._output_dir or Path.home() / "desensitized_output"
            )
            try:
                import json
                from datetime import datetime
                out_dir = Path(out_dir_str)
                stem = Path(path_str).stem
                # HTML audit report
                report_path = out_dir / f"{stem}_report.html"
                generate_report(entries, path_str, report_path)
                logger.info("Report written: %s", report_path)
                # JSON mapping file for restore mode
                # v1.1  position-aware (from review mode — many-to-one safe)
                # v1.0  flat           (from auto mode   — always 1-to-1)
                pos_map = self._review_position_mappings.pop(path_str, None)
                if pos_map:
                    # Review mode: use position-aware mapping built in
                    # _build_position_mapping() — supports full restore of
                    # documents where multiple originals share one placeholder.
                    mapping_data = {
                        "version": "1.1",
                        "source_file": Path(path_str).name,
                        "created": datetime.now().isoformat(timespec="seconds"),
                        "note": (
                            "v1.1 positional format: each placeholder entry "
                            "lists all originals in document order so that "
                            "RestoreEngine can perform lossless occurrence-"
                            "indexed replacement."
                        ),
                        "placeholder_to_original": pos_map,
                    }
                else:
                    # Auto mode: flat mapping is sufficient (1-to-1 by design)
                    ph_to_orig = {e.placeholder: e.original_text for e in entries}
                    mapping_data = {
                        "version": "1.0",
                        "source_file": Path(path_str).name,
                        "created": datetime.now().isoformat(timespec="seconds"),
                        "placeholder_to_original": ph_to_orig,
                    }
                mapping_path = out_dir / f"{stem}_mapping.json"
                with open(mapping_path, "w", encoding="utf-8") as fh:
                    json.dump(mapping_data, fh, ensure_ascii=False, indent=2)
                logger.info("Mapping saved: %s", mapping_path)
            except Exception as exc:
                logger.warning("Report/mapping generation failed for %s: %s", path_str, exc)

    def _on_file_error(self, path_str: str, error_msg: str):
        self._set_file_status(path_str, "status_error", "#FF4D4F", tooltip=error_msg)
        logger.error("File error %s: %s", path_str, error_msg)
        if self._review_panel_ref is not None:
            self._review_panel_ref.set_file_done(path_str, success=False)

    def _on_all_done(self, total: int):
        self._progress_bar.setValue(self._progress_bar.maximum())
        self._progress_label.setText(
            tr("progress_done", total=len(self._files), count=self._total_replacements)
        )
        self._start_btn.setVisible(True)
        self._review_btn.setVisible(True)
        self._stop_btn.setVisible(False)
        self._worker = None
        self._update_start_button()
        if self._total_replacements > 0:
            # Switch to Audit Log page via side nav (page 2 after dashboard insert)
            self._switch_to_page(2)

    def _update_dashboard(self) -> None:
        """Push latest session stats to the Dashboard widget."""
        from collections import Counter
        from core.managers import WhitelistManager as _WM

        entries = self._audit_widget._entries
        recent = [(e.original_text, e.entity_type.value) for e in entries]

        # Top-10 most-replaced terms (grouped by original_text + entity_type)
        counter: Counter = Counter(
            (e.original_text, e.entity_type.value) for e in entries
        )
        top_entities = [
            (text, etype, count)
            for (text, etype), count in counter.most_common(10)
        ]

        self._dashboard.update_stats({
            "files":        self._files_processed_count,
            "entities":     len(entries),
            "replacements": self._total_replacements,
            "custom_count": len(self._custom_widget.get_entries()),
            "whitelist":    len(_WM.load()),
            "top_entities": top_entities,
            "recent":       recent,
        })

    def _update_progress_label(self, _current, _total):
        if self._worker is None:
            self._progress_label.setText(tr("progress_idle"))

    # ──────────────────────────────────────────────────────────────────
    # Custom entities callback
    # ──────────────────────────────────────────────────────────────────

    def _on_custom_entities_changed(self, entries: list):
        pass

    # ──────────────────────────────────────────────────────────────────
    # Restore mode
    # ──────────────────────────────────────────────────────────────────

    def _refresh_restore_texts(self):
        self._desensitize_mode_btn.setText(tr("desensitize_mode_btn"))
        self._restore_mode_btn.setText(tr("restore_mode_btn"))
        self._restore_title_lbl.setText(tr("restore_title"))
        self._restore_sub_lbl.setText(tr("restore_subtitle"))
        self._restore_file_lbl.setText(tr("restore_file_label"))
        self._restore_map_lbl.setText(tr("restore_mapping_label"))
        self._restore_out_lbl.setText(tr("restore_out_label"))
        self._restore_file_btn.setText(tr("restore_browse"))
        self._restore_map_btn.setText(tr("restore_browse"))
        self._restore_out_btn.setText(tr("restore_browse"))
        self._restore_start_btn.setText(tr("restore_start_btn"))
        self._restore_drop.retranslate()
        # Mapping format info
        if get_language() == "zh":
            fmt_hint = (
                "📄  Mapping 文件格式（JSON）说明：\n"
                "脱敏完成后，程序会在输出目录自动生成 <文件名>_mapping.json。\n"
                '文件内容：{ "placeholder_to_original": { "[姓名-1]": "张三", … } }\n'
                "在还原模式中选择该文件即可将占位符替换回原文。"
            )
        else:
            fmt_hint = (
                "📄  Mapping file format (JSON):\n"
                "After desensitization, a <filename>_mapping.json is saved alongside the output.\n"
                'Contents: { "placeholder_to_original": { "[Name-1]": "John", … } }\n'
                "Select that file here to restore the original content."
            )
        self._restore_format_lbl.setText(fmt_hint)

    def _on_restore_file_dropped(self, path_str: str):
        self._restore_file_edit.setText(path_str)

    def _on_browse_restore_file(self):
        ext_list = " ".join(f"*{e}" for e in SUPPORTED_EXTENSIONS)
        path, _ = QFileDialog.getOpenFileName(
            self, tr("dialog_add_files_title"), str(Path.home()),
            f"{tr('dialog_add_files_filter')} ({ext_list})",
        )
        if path:
            self._restore_file_edit.setText(path)

    def _on_browse_restore_mapping(self):
        path, _ = QFileDialog.getOpenFileName(
            self, tr("restore_mapping_label"), str(Path.home()),
            tr("mapping_file_filter"),
        )
        if path:
            self._restore_map_edit.setText(path)

    def _on_browse_restore_output(self):
        folder = QFileDialog.getExistingDirectory(
            self, tr("dialog_output_title"),
            self._restore_out_edit.text() or str(Path.home()),
        )
        if folder:
            self._restore_out_edit.setText(folder)

    def _on_restore_start(self):
        import json

        file_path_str = self._restore_file_edit.text().strip()
        mapping_path_str = self._restore_map_edit.text().strip()

        if not file_path_str:
            self._restore_status_lbl.setText(tr("restore_no_file"))
            self._restore_status_lbl.setObjectName("error_label")
            self._restore_status_lbl.style().unpolish(self._restore_status_lbl)
            self._restore_status_lbl.style().polish(self._restore_status_lbl)
            return
        if not mapping_path_str:
            self._restore_status_lbl.setText(tr("restore_no_mapping"))
            self._restore_status_lbl.setObjectName("error_label")
            self._restore_status_lbl.style().unpolish(self._restore_status_lbl)
            self._restore_status_lbl.style().polish(self._restore_status_lbl)
            return

        try:
            with open(mapping_path_str, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            # Support {placeholder_to_original: {...}} or flat {ph: orig}
            if isinstance(data, dict) and "placeholder_to_original" in data:
                mapping: Dict[str, str] = data["placeholder_to_original"]
            elif isinstance(data, dict):
                mapping = data
            else:
                raise ValueError("Unrecognised mapping format")
        except Exception as exc:
            self._restore_status_lbl.setText(tr("restore_error", msg=str(exc)))
            self._restore_status_lbl.setObjectName("error_label")
            self._restore_status_lbl.style().unpolish(self._restore_status_lbl)
            self._restore_status_lbl.style().polish(self._restore_status_lbl)
            return

        file_path = Path(file_path_str)
        out_dir = Path(self._restore_out_edit.text().strip()
                       or str(Path.home() / "restored_output"))
        out_path = out_dir / f"{file_path.stem}_restored{file_path.suffix}"

        self._restore_start_btn.setEnabled(False)
        self._restore_status_lbl.setText(tr("restore_running"))
        self._restore_status_lbl.setObjectName("status_label")
        self._restore_status_lbl.style().unpolish(self._restore_status_lbl)
        self._restore_status_lbl.style().polish(self._restore_status_lbl)

        self._restore_worker = RestoreWorker(file_path, mapping, out_path)
        self._restore_worker.finished.connect(self._on_restore_done)
        self._restore_worker.start()

    def _on_restore_done(self, success: bool, msg: str):
        self._restore_start_btn.setEnabled(True)
        if success:
            self._restore_status_lbl.setText(tr("restore_done", path=msg))
            self._restore_status_lbl.setObjectName("success_label")
        else:
            self._restore_status_lbl.setText(tr("restore_error", msg=msg))
            self._restore_status_lbl.setObjectName("error_label")
        self._restore_status_lbl.style().unpolish(self._restore_status_lbl)
        self._restore_status_lbl.style().polish(self._restore_status_lbl)

    # ──────────────────────────────────────────────────────────────────
    # Close
    # ──────────────────────────────────────────────────────────────────

    def closeEvent(self, event):
        if self._scan_worker and self._scan_worker.isRunning():
            self._scan_worker.stop()
            self._scan_worker.wait(2000)
        if self._worker and self._worker.isRunning():
            self._worker.stop()
            self._worker.wait(3000)
        for w in self._review_workers:
            if w.isRunning():
                w.stop()
                w.wait(2000)
        super().closeEvent(event)
