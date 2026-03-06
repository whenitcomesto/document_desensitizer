"""
PDF parser using PyMuPDF (fitz).

Strategy:
  1. Walk each page, extract text spans with their bounding boxes.
  2. Run the engine on full-page text to build the replacement map.
  3. For each entity found, use page.search_for() to locate all visual
     occurrences and redact + replace them in one pass.
  4. Save the modified PDF to output_path.
"""
import logging
from pathlib import Path
from typing import List, Dict, Tuple

try:
    import fitz  # PyMuPDF
    FITZ_AVAILABLE = True
except ImportError:
    FITZ_AVAILABLE = False

from parsers.base import BaseParser
from core.engine import DesensitizationEngine
from core.entities import AuditEntry

logger = logging.getLogger(__name__)

# Default fallback font for replacement text
_FONT = "helv"
_FONT_SIZE = 10


class PDFParser(BaseParser):

    def process(
        self,
        input_path: Path,
        output_path: Path,
        engine: DesensitizationEngine,
    ) -> List[AuditEntry]:
        if not FITZ_AVAILABLE:
            raise RuntimeError(
                "PyMuPDF (fitz) is not installed. Run: pip install PyMuPDF"
            )

        engine.reset_document()
        all_entries: List[AuditEntry] = []

        doc = fitz.open(str(input_path))
        try:
            for page_num, page in enumerate(doc, start=1):
                location = f"Page {page_num}"
                page_entries = self._process_page(page, engine, input_path.name, location)
                all_entries.extend(page_entries)

            # Strip document metadata
            doc.set_metadata({
                "author": "",
                "producer": "",
                "creator": "",
                "title": "",
                "subject": "",
                "keywords": "",
            })

            output_path.parent.mkdir(parents=True, exist_ok=True)
            doc.save(str(output_path), garbage=4, deflate=True)
        finally:
            doc.close()

        return all_entries

    def extract_text_chunks(self, input_path: Path):
        from typing import List, Tuple
        chunks: List[Tuple[str, str]] = []
        if not FITZ_AVAILABLE:
            return chunks
        try:
            doc = fitz.open(str(input_path))
            for page_num, page in enumerate(doc, 1):
                text = page.get_text("text").strip()
                if text:
                    chunks.append((text, f"Page {page_num}"))
            doc.close()
        except Exception as exc:
            logger.warning("PDF extract_text_chunks failed: %s", exc)
        return chunks

    # ------------------------------------------------------------------

    def _process_page(
        self,
        page,
        engine: DesensitizationEngine,
        file_name: str,
        location: str,
    ) -> List[AuditEntry]:
        """
        1. Extract full page text.
        2. Run engine → get replacement map.
        3. Search & redact each original text on the page.
        """
        # Collect text with font size info per span so we can use it when inserting
        span_data: List[Tuple[str, float]] = []  # (text, font_size)
        blocks = page.get_text("dict", flags=fitz.TEXT_PRESERVE_WHITESPACE)["blocks"]
        full_page_text_parts = []
        for block in blocks:
            if block.get("type") != 0:  # 0 = text block
                continue
            for line in block.get("lines", []):
                for span in line.get("spans", []):
                    t = span.get("text", "")
                    fs = span.get("size", _FONT_SIZE)
                    span_data.append((t, fs))
                    full_page_text_parts.append(t)

        full_text = "".join(full_page_text_parts)
        if not full_text.strip():
            return []

        modified_text, entries = engine.process_text(full_text, file_name, location)
        if not entries:
            return []

        # Build mapping: original → placeholder  (from audit entries)
        replacement_map: Dict[str, str] = {}
        for entry in entries:
            replacement_map[entry.original_text] = entry.placeholder

        # Apply redactions on page
        for original, placeholder in replacement_map.items():
            self._redact_and_replace(page, original, placeholder)

        return entries

    @staticmethod
    def _redact_and_replace(page, original: str, placeholder: str):
        """Find all visual occurrences of *original* and replace with *placeholder*."""
        try:
            quads = page.search_for(original, quads=True)
            if not quads:
                return
            for quad in quads:
                # add_redact_annot with fill text replaces the original content
                page.add_redact_annot(
                    quad,
                    text=placeholder,
                    fontname=_FONT,
                    fontsize=_FONT_SIZE,
                    fill=(1, 1, 1),       # white background
                    text_color=(0, 0, 0),
                    cross_out=False,
                )
            page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE)
        except Exception as exc:
            logger.warning("PDF redaction failed for %r: %s", original, exc)
