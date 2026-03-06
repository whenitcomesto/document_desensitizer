"""
PowerPoint (.pptx) parser using python-pptx.
Processes all text frames across all slides including notes.
"""
import logging
from pathlib import Path
from typing import List

try:
    from pptx import Presentation
    from pptx.util import Pt
    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False

from parsers.base import BaseParser
from core.engine import DesensitizationEngine
from core.entities import AuditEntry

logger = logging.getLogger(__name__)


class PPTParser(BaseParser):

    def process(
        self,
        input_path: Path,
        output_path: Path,
        engine: DesensitizationEngine,
    ) -> List[AuditEntry]:
        if not PPTX_AVAILABLE:
            raise RuntimeError("python-pptx is not installed. Run: pip install python-pptx")

        engine.reset_document()
        prs = Presentation(str(input_path))
        all_entries: List[AuditEntry] = []

        for slide_num, slide in enumerate(prs.slides, start=1):
            for shape in slide.shapes:
                # Text frames (regular text boxes, titles, content placeholders)
                if shape.has_text_frame:
                    entries = self._process_text_frame(
                        shape.text_frame,
                        engine,
                        input_path.name,
                        f"Slide {slide_num} – Shape '{shape.name}'",
                    )
                    all_entries.extend(entries)

                # Tables
                if shape.has_table:
                    for r_idx, row in enumerate(shape.table.rows, start=1):
                        for c_idx, cell in enumerate(row.cells, start=1):
                            entries = self._process_text_frame(
                                cell.text_frame,
                                engine,
                                input_path.name,
                                f"Slide {slide_num} – Table Row {r_idx} Col {c_idx}",
                            )
                            all_entries.extend(entries)

            # Speaker notes
            if slide.has_notes_slide:
                notes_tf = slide.notes_slide.notes_text_frame
                entries = self._process_text_frame(
                    notes_tf,
                    engine,
                    input_path.name,
                    f"Slide {slide_num} – Notes",
                )
                all_entries.extend(entries)

        # Clear core properties
        try:
            cp = prs.core_properties
            cp.author = "Anonymous"
            cp.last_modified_by = "Anonymous"
            cp.title = ""
            cp.subject = ""
            cp.keywords = ""
            cp.description = ""
            cp.category = ""
        except Exception as exc:
            logger.warning("Could not clear PPT metadata: %s", exc)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(output_path))
        return all_entries

    def extract_text_chunks(self, input_path: Path):
        from typing import List, Tuple
        chunks: List[Tuple[str, str]] = []
        try:
            prs = Presentation(str(input_path))
        except Exception as exc:
            logger.warning("extract_text_chunks failed for %s: %s", input_path, exc)
            return chunks
        for slide_num, slide in enumerate(prs.slides, 1):
            for shape in slide.shapes:
                if shape.has_text_frame:
                    txt = shape.text_frame.text.strip()
                    if txt:
                        chunks.append((txt, f"Slide {slide_num} '{shape.name}'"))
                if shape.has_table:
                    for r, row in enumerate(shape.table.rows, 1):
                        for c, cell in enumerate(row.cells, 1):
                            txt = cell.text_frame.text.strip()
                            if txt:
                                chunks.append((txt, f"Slide {slide_num} Table R{r}C{c}"))
            if slide.has_notes_slide:
                txt = slide.notes_slide.notes_text_frame.text.strip()
                if txt:
                    chunks.append((txt, f"Slide {slide_num} Notes"))
        return chunks

    # ------------------------------------------------------------------

    @staticmethod
    def _process_text_frame(
        text_frame,
        engine: DesensitizationEngine,
        file_name: str,
        location: str,
    ) -> List[AuditEntry]:
        entries = []
        for para in text_frame.paragraphs:
            full_text = para.text
            if not full_text.strip():
                continue
            modified, para_entries = engine.process_text(full_text, file_name, location)
            if not para_entries:
                continue
            # Apply: put all modified text in first run, clear rest
            if para.runs:
                first_run = para.runs[0]
                first_run.text = modified
                for run in para.runs[1:]:
                    run.text = ""
            entries.extend(para_entries)
        return entries
