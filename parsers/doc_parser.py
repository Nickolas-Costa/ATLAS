"""
Parser para Arquivos Word Legados (.doc, .dot) com Extração Binária Nativa e Robustez (Zero Dependências)
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, InvalidDocumentError
from parsers.text_parser import TextDocumentParser

class DocDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        paragraphs: List[str] = []

        try:
            raw_bytes = file_path.read_bytes()
            
            # Tenta decodificar trechos UTF-16LE legíveis comuns em arquivos .doc
            utf16_text = ""
            try:
                # Procura por sequências legíveis de caracteres Unicode
                decoded = raw_bytes.decode("utf-16-le", errors="ignore")
                matches = re.findall(r'[\w\s.,;:!?()\/\-\n\r\tÀ-ÿ]{5,}', decoded)
                if matches:
                    utf16_text = "\n".join(m.strip() for m in matches if len(m.strip()) > 3)
            except Exception:
                utf16_text = ""

            # Procura também por sequências ASCII / Latin1 legíveis
            ascii_text = ""
            try:
                matches_ascii = re.findall(rb'[\x20-\x7E\xA0-\xFF\r\n\t]{6,}', raw_bytes)
                if matches_ascii:
                    lines = [m.decode("latin-1", errors="ignore").strip() for m in matches_ascii]
                    ascii_text = "\n".join(l for l in lines if len(l) > 3)
            except Exception:
                ascii_text = ""

            # Escolha do melhor bloco extraído
            extracted_text = utf16_text if len(utf16_text) > len(ascii_text) else ascii_text
            
            if not extracted_text.strip():
                # Fallback: tentar extração por linhas limpas
                decoded_raw = raw_bytes.decode("utf-8", errors="ignore")
                clean_lines = [line.strip() for line in decoded_raw.splitlines() if len(line.strip()) > 4]
                extracted_text = "\n".join(clean_lines)

            paragraphs = [p.strip() for p in extracted_text.splitlines() if p.strip()]

        except Exception as e:
            raise InvalidDocumentError(f"DOC inválido ({file_path.name}): {e}") from e

        raw_content = "\n\n".join(paragraphs)
        pages_data = []

        chunk_accum = []
        current_page = 1
        for p in paragraphs:
            chunk_accum.append(p)
            if len("\n".join(chunk_accum)) > 1200:
                pages_data.append({
                    "page_number": current_page,
                    "section_title": chunk_accum[0][:60],
                    "text": "\n".join(chunk_accum),
                    "tables": []
                })
                chunk_accum = []
                current_page += 1

        if chunk_accum or not pages_data:
            pages_data.append({
                "page_number": current_page,
                "section_title": chunk_accum[0][:60] if chunk_accum else "Documento",
                "text": "\n".join(chunk_accum) if chunk_accum else raw_content,
                "tables": []
            })

        filename = file_path.stem
        code = self._text_fallback._extract_code(filename, raw_content)
        title = self._text_fallback._extract_title(filename, raw_content)
        category = self._text_fallback._extract_category(code, title, raw_content)
        v_label, eff_date = self._text_fallback._extract_version_and_date(filename, raw_content)

        return {
            "code": code,
            "title": title,
            "category": category,
            "version_label": v_label,
            "effective_date": eff_date,
            "total_pages": len(pages_data),
            "pages": pages_data
        }
