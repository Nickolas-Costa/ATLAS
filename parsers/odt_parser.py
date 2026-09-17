"""
Parser para Arquivos OpenDocument Text (.odt) com Leitura Nativa XML (Zero Dependências)
"""

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, InvalidDocumentError
from parsers.text_parser import TextDocumentParser

class ODTDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        paragraphs: List[str] = []

        try:
            with zipfile.ZipFile(file_path) as z:
                xml_content = z.read("content.xml")
                tree = ET.fromstring(xml_content)

                # Extrai todo o texto dentro dos nós de texto
                for elem in tree.iter():
                    tag = elem.tag.split("}")[-1] if "}" in elem.tag else elem.tag
                    if tag in {"p", "h"}:
                        text_parts = []
                        if elem.text:
                            text_parts.append(elem.text)
                        for child in elem:
                            if child.text:
                                text_parts.append(child.text)
                            if child.tail:
                                text_parts.append(child.tail)
                        p_text = "".join(text_parts).strip()
                        if p_text:
                            paragraphs.append(p_text)
        except Exception as e:
            raise InvalidDocumentError(f"ODT inválido ({file_path.name}): {e}") from e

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
