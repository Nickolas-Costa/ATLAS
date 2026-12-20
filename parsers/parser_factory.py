"""
Fábrica e Roteador de Parsers de Documentos com Suporte Completo a ZIP, RTF, PDF, DOCX e XLSX
"""

from core.jobguard import JobAborted
from pathlib import Path
from typing import Dict, Any
from parsers.base import (
    BaseDocumentParser,
    EmptyDocumentError,
    InvalidDocumentError,
    UnsupportedDocumentError,
)
from parsers.text_parser import TextDocumentParser
from parsers.rtf_parser import RTFDocumentParser
from parsers.pdf_parser import PDFDocumentParser
from parsers.docx_parser import DocxDocumentParser
from parsers.odt_parser import ODTDocumentParser
from parsers.doc_parser import DocDocumentParser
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
        ".docm": DocxDocumentParser(),
        ".dotx": DocxDocumentParser(),
        ".dotm": DocxDocumentParser(),
        ".odt": ODTDocumentParser(),
        ".doc": DocDocumentParser(),
        ".dot": DocDocumentParser(),
        ".xlsx": XlsxDocumentParser(),
        ".csv": XlsxDocumentParser(),
    }

    @classmethod
    def parse_file(cls, file_path: Path) -> Dict[str, Any]:
        file_path = Path(file_path)
        if not file_path.exists() or not file_path.is_file():
            raise InvalidDocumentError(f"Arquivo inexistente ou inválido: {file_path}")
        ext = file_path.suffix.lower()
        parser = cls._parsers.get(ext)
        if parser is None:
            raise UnsupportedDocumentError(f"Formato de documento não suportado: {ext or '(sem extensão)'}")

        try:
            parsed = parser.parse(file_path)
        except (EmptyDocumentError, InvalidDocumentError, UnsupportedDocumentError, JobAborted):
            raise
        except Exception as exc:
            raise InvalidDocumentError(f"Falha ao processar {file_path.name}: {exc}") from exc

        if not isinstance(parsed, dict):
            raise InvalidDocumentError(f"Parser de {file_path.name} retornou resultado inválido")
        pages = parsed.get("pages")
        if not isinstance(pages, list):
            raise InvalidDocumentError(f"Parser de {file_path.name} não retornou páginas válidas")

        valid_pages = []
        for page in pages:
            if not isinstance(page, dict):
                raise InvalidDocumentError(f"Página inválida em {file_path.name}")
            text = page.get("text", "")
            tables = page.get("tables", [])
            if not isinstance(text, str) or not isinstance(tables, list):
                raise InvalidDocumentError(f"Conteúdo de página inválido em {file_path.name}")
            clean_tables = [table for table in tables if isinstance(table, str) and table.strip()]
            if text.strip() or clean_tables:
                clean_page = dict(page)
                clean_page["text"] = text.strip()
                clean_page["tables"] = clean_tables
                valid_pages.append(clean_page)

        if not valid_pages:
            raise EmptyDocumentError(f"Nenhum conteúdo legível encontrado em {file_path.name}")
        parsed["pages"] = valid_pages
        parsed["total_pages"] = len(valid_pages)
        return parsed
