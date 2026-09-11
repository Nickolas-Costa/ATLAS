"""
Parser Nativo de Arquivos RTF (Rich Text Format) para Normativos do Atlas
Suporta caracteres Windows CP1252, unicode \\uN e preservação de numeração hierárquica (ex: 8.1.5).
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from parsers.base import BaseDocumentParser, InvalidDocumentError
from parsers.text_parser import TextDocumentParser

class RTFDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        with open(file_path, "rb") as f:
            raw_bytes = f.read()
        if not raw_bytes.lstrip().startswith(b"{\\rtf"):
            raise InvalidDocumentError(f"Assinatura RTF inválida: {file_path.name}")

        text = self._strip_rtf(raw_bytes)
        filename = file_path.stem

        code = self._text_fallback._extract_code(filename, text)
        title = self._text_fallback._extract_title(filename, text)
        category = self._text_fallback._extract_category(code, title, text)
        v_label, eff_date = self._text_fallback._extract_version_and_date(filename, text)

        # Divisão em seções / itens hierárquicos (ex: 8.1, 8.1.5, CAPÍTULO II, Art. 4º)
        raw_sections = re.split(r'\n(?=(?:[0-9]{1,2}(?:\.[0-9]{1,2}){1,4}\b|[#=]{1,3}\s+|\b(?:CAP[IÍ]TULO|ITEM|SE[CÇ][AÃ]O|ART\.?)\s+\d+))', text)
        if len(raw_sections) <= 1:
            raw_sections = [p.strip() for p in text.split("\n\n") if p.strip()]

        pages = []
        for idx, sec in enumerate(raw_sections, 1):
            sec = sec.strip()
            if not sec:
                continue
            lines = sec.split("\n")
            first_line = lines[0].replace("#", "").strip()
            sec_title = first_line[:70] if len(first_line) > 3 else f"Item {idx}"

            pages.append({
                "page_number": idx,
                "section_title": sec_title,
                "text": sec,
                "tables": []
            })

        return {
            "code": code,
            "title": title,
            "category": category,
            "version_label": v_label,
            "effective_date": eff_date,
            "total_pages": len(pages) if pages else 1,
            "pages": pages
        }

    def _strip_rtf(self, raw_bytes: bytes) -> str:
        """Decodifica e limpa texto RTF sem bibliotecas pesadas externas."""
        try:
            rtf_text = raw_bytes.decode('cp1252', errors='ignore')
        except Exception:
            rtf_text = raw_bytes.decode('utf-8', errors='ignore')

        # Substituição de escapes hexadecimais como \'e1 -> á
        def hex_replace(match):
            hex_val = match.group(1)
            try:
                return bytes.fromhex(hex_val).decode('cp1252')
            except Exception:
                return ""

        rtf_text = re.sub(r"\\\'([0-9a-fA-F]{2})", hex_replace, rtf_text)

        # Substituição de caracteres Unicode \u1234?
        def unicode_replace(match):
            code_point = int(match.group(1))
            if code_point < 0:
                code_point += 65536
            try:
                return chr(code_point)
            except Exception:
                return ""

        rtf_text = re.sub(r"\\u(-?\d+)\??", unicode_replace, rtf_text)

        # Remove grupos de fontes, cores, estilos de cabeçalho
        rtf_text = re.sub(r"\{\\fonttbl[^{}]*\}", "", rtf_text)
        rtf_text = re.sub(r"\{\\colortbl[^{}]*\}", "", rtf_text)
        rtf_text = re.sub(r"\{\\stylesheet[^{}]*\}", "", rtf_text)
        rtf_text = re.sub(r"\{\\info[^{}]*\}", "", rtf_text)
        rtf_text = re.sub(r"\{\\\*\\[^{}]*\}", "", rtf_text)

        # Trata quebras de parágrafo e linha no RTF
        rtf_text = re.sub(r"\\par\b", "\n", rtf_text)
        rtf_text = re.sub(r"\\line\b", "\n", rtf_text)
        rtf_text = re.sub(r"\\tab\b", "    ", rtf_text)

        # Remove tags de controle RTF restantes (ex: \b, \i, \fs24, \cf1)
        rtf_text = re.sub(r"\\[a-zA-Z0-9\-]+\b ?", "", rtf_text)

        # Remove chaves de agrupamento
        rtf_text = rtf_text.replace("{", "").replace("}", "")

        # Normaliza espaços e quebras de linha
        lines = [line.strip() for line in rtf_text.splitlines() if line.strip()]
        return "\n\n".join(lines)
