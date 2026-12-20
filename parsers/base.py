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

def group_paragraphs(paragraphs: List[str], limit: int = 1200) -> List[str]:
    """Junta parágrafos em blocos de ~limit caracteres (unidade de "página" sem paginação real)."""
    blocks, current = [], []
    for para in paragraphs:
        current.append(para)
        if len("\n".join(current)) > limit:
            blocks.append("\n".join(current))
            current = []
    if current:
        blocks.append("\n".join(current))
    return blocks


def blocks_to_pages(blocks: List[str]) -> List[Dict[str, Any]]:
    return [
        {"page_number": i, "section_title": block.split("\n", 1)[0][:60], "text": block, "tables": []}
        for i, block in enumerate(blocks, 1)
    ] or [{"page_number": 1, "section_title": "Documento", "text": "", "tables": []}]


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
