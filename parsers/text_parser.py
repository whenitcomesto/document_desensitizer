"""Plain text / CSV / Markdown parser."""
import logging
from pathlib import Path
from typing import List

from parsers.base import BaseParser
from core.engine import DesensitizationEngine
from core.entities import AuditEntry

logger = logging.getLogger(__name__)


class TextParser(BaseParser):

    def process(
        self,
        input_path: Path,
        output_path: Path,
        engine: DesensitizationEngine,
    ) -> List[AuditEntry]:
        engine.reset_document()

        # Try common encodings
        text = None
        for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk", "latin-1"):
            try:
                text = input_path.read_text(encoding=enc)
                used_enc = enc
                break
            except (UnicodeDecodeError, LookupError):
                continue

        if text is None:
            raise ValueError(f"Cannot decode {input_path.name} with any known encoding.")

        all_entries: List[AuditEntry] = []
        modified_lines = []

        for line_num, line in enumerate(text.splitlines(keepends=True), start=1):
            location = f"Line {line_num}"
            modified_line, entries = engine.process_text(
                line, input_path.name, location
            )
            modified_lines.append(modified_line)
            all_entries.extend(entries)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text("".join(modified_lines), encoding=used_enc)
        return all_entries

    def extract_text_chunks(self, input_path: Path):
        from typing import List, Tuple
        chunks: List[Tuple[str, str]] = []
        for enc in ("utf-8", "utf-8-sig", "gb18030", "gbk", "latin-1"):
            try:
                text = input_path.read_text(encoding=enc)
                for i, line in enumerate(text.splitlines(), 1):
                    if line.strip():
                        chunks.append((line, f"Line {i}"))
                return chunks
            except (UnicodeDecodeError, LookupError):
                continue
        return chunks
