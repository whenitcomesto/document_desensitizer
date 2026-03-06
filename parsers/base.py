from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Tuple
from core.entities import AuditEntry
from core.engine import DesensitizationEngine


class BaseParser(ABC):

    @abstractmethod
    def process(
        self,
        input_path: Path,
        output_path: Path,
        engine: DesensitizationEngine,
    ) -> List[AuditEntry]:
        """Read, desensitize, write. Returns list of all replacements."""
        ...

    @abstractmethod
    def extract_text_chunks(self, input_path: Path) -> List[Tuple[str, str]]:
        """
        Extract (text, location) pairs without modifying the document.
        Used by the pre-scan worker for human review mode.
        """
        ...
