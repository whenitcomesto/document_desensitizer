"""
Excel (.xlsx) parser using openpyxl.
Processes cell values across all sheets, including sheet names if they contain PII.
"""
import logging
from pathlib import Path
from typing import List

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

from parsers.base import BaseParser
from core.engine import DesensitizationEngine
from core.entities import AuditEntry

logger = logging.getLogger(__name__)


class ExcelParser(BaseParser):

    def process(
        self,
        input_path: Path,
        output_path: Path,
        engine: DesensitizationEngine,
    ) -> List[AuditEntry]:
        if not OPENPYXL_AVAILABLE:
            raise RuntimeError("openpyxl is not installed. Run: pip install openpyxl")

        engine.reset_document()
        wb = openpyxl.load_workbook(str(input_path))
        all_entries: List[AuditEntry] = []

        for sheet in wb.worksheets:
            sheet_name = sheet.title

            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value is None:
                        continue
                    cell_text = str(cell.value)
                    if not cell_text.strip():
                        continue

                    location = (
                        f"Sheet '{sheet_name}' – "
                        f"Row {cell.row} Col {cell.column_letter}"
                    )
                    modified, entries = engine.process_text(
                        cell_text, input_path.name, location
                    )
                    if entries:
                        cell.value = modified
                        all_entries.extend(entries)

            # Process comments (notes)
            if sheet.comments:
                for (coord, comment) in list(sheet.comments.items()):
                    if comment.text and comment.text.strip():
                        location = f"Sheet '{sheet_name}' – Comment at {coord}"
                        modified, entries = engine.process_text(
                            comment.text, input_path.name, location
                        )
                        if entries:
                            comment.text = modified
                            all_entries.extend(entries)

        # Clear workbook properties
        try:
            wb.properties.creator = "Anonymous"
            wb.properties.lastModifiedBy = "Anonymous"
            wb.properties.title = ""
            wb.properties.subject = ""
            wb.properties.description = ""
            wb.properties.keywords = ""
            wb.properties.category = ""
        except Exception as exc:
            logger.warning("Could not clear Excel metadata: %s", exc)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        wb.save(str(output_path))
        return all_entries

    def extract_text_chunks(self, input_path: Path):
        from typing import List, Tuple
        chunks: List[Tuple[str, str]] = []
        try:
            wb = openpyxl.load_workbook(str(input_path), read_only=True)
        except Exception as exc:
            logger.warning("extract_text_chunks failed for %s: %s", input_path, exc)
            return chunks
        for sheet in wb.worksheets:
            for row in sheet.iter_rows():
                for cell in row:
                    if cell.value and str(cell.value).strip():
                        loc = f"Sheet '{sheet.title}' R{cell.row}C{cell.column}"
                        chunks.append((str(cell.value), loc))
        wb.close()
        return chunks
