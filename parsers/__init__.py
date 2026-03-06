from pathlib import Path
from parsers.pdf_parser import PDFParser
from parsers.word_parser import WordParser
from parsers.excel_parser import ExcelParser
from parsers.ppt_parser import PPTParser
from parsers.text_parser import TextParser


_EXTENSION_MAP = {
    ".pdf":  PDFParser,
    ".docx": WordParser,
    ".doc":  WordParser,
    ".xlsx": ExcelParser,
    ".xls":  ExcelParser,
    ".pptx": PPTParser,
    ".ppt":  PPTParser,
    ".txt":  TextParser,
    ".csv":  TextParser,
    ".md":   TextParser,
}

SUPPORTED_EXTENSIONS = set(_EXTENSION_MAP.keys())


def get_parser(file_path: Path):
    ext = file_path.suffix.lower()
    cls = _EXTENSION_MAP.get(ext)
    if cls is None:
        raise ValueError(f"Unsupported file type: {ext}")
    return cls()
