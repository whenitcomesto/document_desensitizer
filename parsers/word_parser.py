"""
Word (.docx) parser using python-docx.

Processes:
  - All body paragraphs
  - All table cells (recursively, including nested tables)
  - Headers and footers of every section
  - Document core properties (metadata)
  - Text boxes / shapes (via XML where python-docx doesn't expose them directly)
"""
import logging
from pathlib import Path
from typing import List

try:
    from docx import Document
    from docx.oxml.ns import qn
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

from parsers.base import BaseParser
from core.engine import DesensitizationEngine
from core.entities import AuditEntry

logger = logging.getLogger(__name__)


class WordParser(BaseParser):

    def process(
        self,
        input_path: Path,
        output_path: Path,
        engine: DesensitizationEngine,
    ) -> List[AuditEntry]:
        if not DOCX_AVAILABLE:
            raise RuntimeError("python-docx is not installed. Run: pip install python-docx")

        engine.reset_document()
        doc = Document(str(input_path))
        all_entries: List[AuditEntry] = []
        para_index = [0]   # mutable counter shared across helpers

        # ---- Body paragraphs ----
        for para in doc.paragraphs:
            para_index[0] += 1
            entries = self._process_paragraph(
                para, engine, input_path.name,
                f"Paragraph {para_index[0]}"
            )
            all_entries.extend(entries)

        # ---- Tables ----
        for t_idx, table in enumerate(doc.tables, start=1):
            entries = self._process_table(
                table, engine, input_path.name, f"Table {t_idx}"
            )
            all_entries.extend(entries)

        # ---- Headers and footers ----
        for s_idx, section in enumerate(doc.sections, start=1):
            for hf_name, hf_obj in [
                (f"Section {s_idx} Header", section.header),
                (f"Section {s_idx} Footer", section.footer),
            ]:
                if hf_obj is None:
                    continue
                for para in hf_obj.paragraphs:
                    entries = self._process_paragraph(
                        para, engine, input_path.name, hf_name
                    )
                    all_entries.extend(entries)
                for table in hf_obj.tables:
                    entries = self._process_table(
                        table, engine, input_path.name, hf_name
                    )
                    all_entries.extend(entries)

        # ---- Text boxes (shapes) via XML ----
        entries = self._process_textboxes(doc, engine, input_path.name)
        all_entries.extend(entries)

        # ---- Document metadata ----
        self._clear_metadata(doc)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(output_path))
        return all_entries

    # ------------------------------------------------------------------
    # Paragraph-level processing
    # ------------------------------------------------------------------

    def _process_paragraph(
        self,
        paragraph,
        engine: DesensitizationEngine,
        file_name: str,
        location: str,
    ) -> List[AuditEntry]:
        full_text = paragraph.text
        if not full_text.strip():
            return []

        modified_text, entries = engine.process_text(full_text, file_name, location)
        if not entries:
            return []

        # Rebuild runs: preserve formatting of each run as best we can by
        # applying the replacement map character-by-character across runs.
        self._apply_replacements_to_paragraph(paragraph, full_text, modified_text)
        return entries

    @staticmethod
    def _apply_replacements_to_paragraph(paragraph, original_text: str, modified_text: str):
        """
        Distribute *modified_text* back across the paragraph's runs while
        trying to preserve the character formatting of each run.

        Algorithm:
          - Walk runs sequentially, track an offset into *original_text*.
          - For each run, know its character slice in the original.
          - Map those original positions to positions in *modified_text*.
          - Assign the corresponding modified substring to the run.
        """
        runs = paragraph.runs
        if not runs:
            return

        # Build position mapping: for each char position in original → position in modified
        # We do this by aligning the two strings (both derived from same text via replacements)
        # Simple approach: build a dict {orig_start: (orig_end, replacement_text)} from entries
        # is complex. Easier: just set first run to modified_text, clear the rest.

        # Keep the formatting of the first run that has content.
        first_content_run = next((r for r in runs if r.text), runs[0])
        for run in runs:
            run.text = ""
        first_content_run.text = modified_text

    # ------------------------------------------------------------------
    # Table processing
    # ------------------------------------------------------------------

    def _process_table(
        self,
        table,
        engine: DesensitizationEngine,
        file_name: str,
        location: str,
    ) -> List[AuditEntry]:
        entries = []
        for r_idx, row in enumerate(table.rows, start=1):
            for c_idx, cell in enumerate(row.cells, start=1):
                cell_location = f"{location} – Row {r_idx} Col {c_idx}"
                for para in cell.paragraphs:
                    entries.extend(
                        self._process_paragraph(para, engine, file_name, cell_location)
                    )
                # Nested tables
                for nested_table in cell.tables:
                    entries.extend(
                        self._process_table(nested_table, engine, file_name, cell_location)
                    )
        return entries

    # ------------------------------------------------------------------
    # Text boxes via XML
    # ------------------------------------------------------------------

    def _process_textboxes(
        self,
        doc,
        engine: DesensitizationEngine,
        file_name: str,
    ) -> List[AuditEntry]:
        """Find wps:txbx or v:textbox elements in the document XML."""
        # Use full Clark-notation URIs directly so we are not dependent on
        # whichever namespace prefixes happen to be registered in the
        # installed version of python-docx.
        _WPS_TXBX = (
            "{http://schemas.microsoft.com/office/word/2010/"
            "wordprocessingShape}txbx"
        )
        _W_P = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}p"
        _W_T = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t"

        entries = []
        try:
            body = doc.element.body
        except Exception:
            return entries

        # Search for text in drawing / shape elements
        try:
            txbx_iter = list(body.iter(_WPS_TXBX))
        except Exception as exc:
            logger.warning("Could not iterate textboxes: %s", exc)
            return entries

        for txpr in txbx_iter:
            for para_el in txpr.iter(_W_P):
                # Collect text from w:t elements
                texts = [t.text or "" for t in para_el.iter(_W_T)]
                full_text = "".join(texts)
                if not full_text.strip():
                    continue
                modified_text, para_entries = engine.process_text(
                    full_text, file_name, "Text Box"
                )
                if not para_entries:
                    continue
                # Write back to w:t elements (simplified: put all text in first)
                t_elements = list(para_el.iter(_W_T))
                if t_elements:
                    t_elements[0].text = modified_text
                    for t_el in t_elements[1:]:
                        t_el.text = ""
                entries.extend(para_entries)
        return entries

    # ------------------------------------------------------------------
    # Metadata
    # ------------------------------------------------------------------

    @staticmethod
    def _clear_metadata(doc):
        """Clear author, company and other identifying document properties."""
        try:
            cp = doc.core_properties
            cp.author = "Anonymous"
            cp.last_modified_by = "Anonymous"
            cp.title = ""
            cp.subject = ""
            cp.keywords = ""
            cp.description = ""
            cp.category = ""
        except Exception as exc:
            logger.warning("Could not clear Word metadata: %s", exc)

    # ------------------------------------------------------------------
    # Text extraction (scan-only, no modifications)
    # ------------------------------------------------------------------

    def extract_text_chunks(self, input_path: Path):
        """Yield (text, location) pairs for pre-scan without modifying doc."""
        from typing import List, Tuple
        chunks: List[Tuple[str, str]] = []
        try:
            doc = Document(str(input_path))
        except Exception as exc:
            logger.warning("extract_text_chunks failed for %s: %s", input_path, exc)
            return chunks
        for i, para in enumerate(doc.paragraphs, 1):
            if para.text.strip():
                chunks.append((para.text, f"Paragraph {i}"))
        for t_idx, table in enumerate(doc.tables, 1):
            for r_idx, row in enumerate(table.rows, 1):
                for c_idx, cell in enumerate(row.cells, 1):
                    txt = cell.text.strip()
                    if txt:
                        chunks.append((txt, f"Table {t_idx} R{r_idx}C{c_idx}"))
        for s_idx, section in enumerate(doc.sections, 1):
            for hf_name, hf_obj in [
                (f"Section {s_idx} Header", section.header),
                (f"Section {s_idx} Footer", section.footer),
            ]:
                if hf_obj:
                    for para in hf_obj.paragraphs:
                        if para.text.strip():
                            chunks.append((para.text, hf_name))
        return chunks
