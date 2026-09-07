"""
Parser para Arquivos PDF de Normativos (100% Offline, local-first)
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser
from parsers.text_parser import TextDocumentParser

class PDFDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        pages_data = []
        raw_full_text = ""

        # Tentativa 1: pypdf ou pdfplumber
        try:
            import pypdf
            reader = pypdf.PdfReader(str(file_path))
            for idx, page in enumerate(reader.pages, 1):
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
        except Exception as e:
            # Tentativa 2: Extração binária simples de texto embutido
            print(f"[PDFParser] Usando extração básica para {file_path.name}: {e}")
            try:
                with open(file_path, "rb") as f:
                    content_bytes = f.read()
                # Extrai streams de texto legíveis
                strings = re.findall(b"[a-zA-Z0-9.,;:!? /()\n-]{4,}", content_bytes)
                extracted_text = " ".join([s.decode("latin1", errors="ignore") for s in strings])
                raw_full_text = extracted_text
                pages_data.append({
                    "page_number": 1,
                    "section_title": "Conteúdo Extraído",
                    "text": extracted_text[:8000],
                    "tables": []
                })
            except Exception:
                pass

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
