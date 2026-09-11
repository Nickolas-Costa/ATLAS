"""
Interface Base para Parsers de Documentos do Atlas
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any
from pathlib import Path


class DocumentParserError(Exception):
    """Erro esperado ao validar ou extrair um documento."""


class UnsupportedDocumentError(DocumentParserError):
    pass


class InvalidDocumentError(DocumentParserError):
    pass


class EmptyDocumentError(DocumentParserError):
    pass


class ArchiveSecurityError(InvalidDocumentError):
    pass

class BaseDocumentParser(ABC):
    @abstractmethod
    def parse(self, file_path: Path) -> Dict[str, Any]:
        """
        Extrai o conteúdo e estrutura do arquivo.
        Retorno esperado:
        {
            "code": str,             # ex: "MN_HAB_001"
            "title": str,            # ex: "Manual de Crédito Imobiliário"
            "category": str,         # ex: "Habitação"
            "version_label": str,    # ex: "v2 - Março/2026"
            "effective_date": str,   # ex: "2026-03-01"
            "total_pages": int,
            "pages": [
                {
                    "page_number": int,
                    "section_title": str,
                    "text": str,
                    "tables": List[str]
                }
            ]
        }
        """
        pass
