"""
Parser para Arquivos PDF de Normativos (100% Offline, local-first)
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from core.jobguard import JobAborted, checkpoint
from parsers.base import BaseDocumentParser, EmptyDocumentError, InvalidDocumentError
from parsers.text_parser import TextDocumentParser

class PDFDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        with open(file_path, "rb") as source:
            if source.read(5) != b"%PDF-":
                raise InvalidDocumentError(f"Assinatura PDF inválida: {file_path.name}")
        pages_data = []
        raw_full_text = ""

        # Tentativa 1: pypdf ou pdfplumber
        try:
            import pypdf
            reader = pypdf.PdfReader(str(file_path))
            for idx, page in enumerate(reader.pages, 1):
                checkpoint()
                text = page.extract_text() or ""
                raw_full_text += f"\n\n--- Página {idx} ---\n" + text
                
                # Detectar título de seção na página
                lines = [l.strip() for l in text.split("\n") if l.strip()]
                section_title = lines[0][:60] if lines else f"Página {idx}"

                pages_data.append({
                    "page_number": idx,
                    "section_title": section_title,
                    "text": text,
                    "tables": []
                })
        except JobAborted:
            raise
        except Exception as e:
            # Sem fallback binário: bytes comprimidos do PDF virariam lixo indexado na busca.
            raise InvalidDocumentError(f"PDF inválido ou corrompido ({file_path.name}): {e}") from e

        if not any(p["text"].strip() for p in pages_data):
            raise EmptyDocumentError(
                f"{file_path.name} não tem texto selecionável (PDF digitalizado/imagem). "
                "Use um PDF com texto ou a versão .doc/.docx do normativo."
            )

        filename = file_path.stem
        code = self._text_fallback._extract_code(filename, raw_full_text)
        title = self._text_fallback._extract_title(filename, raw_full_text)
        category = self._text_fallback._extract_category(code, title, raw_full_text)
        v_label, eff_date = self._text_fallback._extract_version_and_date(filename, raw_full_text)

        return {
            "code": code,
            "title": title,
            "category": category,
            "version_label": v_label,
            "effective_date": eff_date,
            "total_pages": len(pages_data) if pages_data else 1,
            "pages": pages_data
        }
