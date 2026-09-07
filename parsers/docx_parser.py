"""
Parser para Arquivos Word (.docx) com Leitura Nativa XML (Zero Dependências Obrigatórias)
"""

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, InvalidDocumentError
from parsers.text_parser import TextDocumentParser

class DocxDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        full_text = []
        paragraphs = []

        try:
            with zipfile.ZipFile(file_path) as z:
                xml_content = z.read("word/document.xml")
                tree = ET.fromstring(xml_content)
                
                # Namespace do Word XML
                ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
                
                for p in tree.findall('.//w:p', ns):
                    p_text = "".join([t.text for t in p.findall('.//w:t', ns) if t.text])
                    if p_text.strip():
                        paragraphs.append(p_text.strip())
        except Exception as e:
            raise InvalidDocumentError(f"DOCX inválido ({file_path.name}): {e}") from e

        raw_content = "\n\n".join(paragraphs)
        pages_data = []

        # Agrupar parágrafos em blocos/páginas simuladas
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
