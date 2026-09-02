"""
Fábrica e Roteador de Parsers de Documentos com Suporte Completo a ZIP, RTF, PDF, DOCX e XLSX
"""

from pathlib import Path
from typing import Dict, Any
from parsers.base import BaseDocumentParser
from parsers.text_parser import TextDocumentParser
from parsers.rtf_parser import RTFDocumentParser
from parsers.pdf_parser import PDFDocumentParser
from parsers.docx_parser import DocxDocumentParser
from parsers.xlsx_parser import XlsxDocumentParser
from parsers.zip_parser import ZipPackageParser

class DocumentParserFactory:
    _parsers = {
        ".zip": ZipPackageParser(),
        ".rtf": RTFDocumentParser(),
        ".txt": TextDocumentParser(),
        ".md": TextDocumentParser(),
        ".pdf": PDFDocumentParser(),
        ".docx": DocxDocumentParser(),
        ".xlsx": XlsxDocumentParser(),
        ".csv": XlsxDocumentParser(),
    }

    @classmethod
    def parse_file(cls, file_path: Path) -> Dict[str, Any]:
        ext = file_path.suffix.lower()
        parser = cls._parsers.get(ext, TextDocumentParser())
        return parser.parse(file_path)
