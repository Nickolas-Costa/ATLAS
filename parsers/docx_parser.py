"""
Parser para Arquivos Word (.docx) com Leitura Nativa XML (Zero Dependências Obrigatórias)
"""

import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, InvalidDocumentError, blocks_to_pages, group_paragraphs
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
        pages_data = blocks_to_pages(group_paragraphs(paragraphs))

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
