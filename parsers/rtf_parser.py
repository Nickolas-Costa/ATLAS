"""
Parser Nativo de Arquivos RTF (Rich Text Format) para Normativos do Atlas
Suporta caracteres Windows CP1252, unicode \\uN e preservação de numeração hierárquica (ex: 8.1.5).
"""

import re
from pathlib import Path
from typing import Dict, Any, List
from core.jobguard import checkpoint
from parsers.base import BaseDocumentParser, InvalidDocumentError, group_paragraphs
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
            # Sem numeração de itens: agrupa parágrafos em blocos como DOC/DOCX.
            raw_sections = group_paragraphs([p.strip() for p in text.split("\n\n") if p.strip()])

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

    # Grupos que não são texto do documento (tabelas internas, metadados, imagens, código de campos).
    _SKIP_DESTINATIONS = frozenset({
        "fonttbl", "colortbl", "stylesheet", "info", "pict", "object", "themedata",
        "colorschememapping", "datastore", "latentstyles", "listtable", "listoverridetable",
        "rsidtbl", "generator", "xmlnstbl", "fldinst", "filetbl", "revtbl", "mmathPr",
        "header", "headerl", "headerr", "headerf", "footer", "footerl", "footerr", "footerf",
        "bkmkstart", "bkmkend", "pgdsctbl", "listtext", "pntext", "pntxta", "pntxtb",
    })
    _SPECIAL = {
        "par": "\n", "line": "\n", "sect": "\n", "page": "\n", "row": "\n",
        "cell": " | ", "tab": "\t", "emdash": "\u2014", "endash": "\u2013",
        "bullet": "\u2022", "lquote": "\u2018", "rquote": "\u2019",
        "ldblquote": "\u201c", "rdblquote": "\u201d", "emspace": " ", "enspace": " ", "qmspace": " ",
    }
    _TOKEN = re.compile(
        r"\\([a-z]{1,32})(-?\d{1,10})?[ ]?|\\'([0-9a-f]{2})|\\([^a-z])|([{}])|[\r\n]+|([^\\{}\r\n]+)",
        re.IGNORECASE | re.DOTALL,
    )

    def _strip_rtf(self, raw_bytes: bytes) -> str:
        """RTF -> texto por máquina de estados (respeita grupos aninhados e \\ucN)."""
        rtf = raw_bytes.decode("latin-1")
        codepage_match = re.search(r"\\ansicpg(\d+)", rtf[:2000])
        codepage = f"cp{codepage_match.group(1)}" if codepage_match else "cp1252"
        try:
            "".encode(codepage)
        except LookupError:
            codepage = "cp1252"

        stack = []
        ignorable = False
        uc_skip = 1
        pending_skip = 0
        out: List[str] = []
        for count, match in enumerate(self._TOKEN.finditer(rtf)):
            if not count & 0xFFF:
                checkpoint()
            word, arg, hexcode, char, brace, tchar = match.groups()
            if brace:
                pending_skip = 0
                if brace == "{":
                    stack.append((uc_skip, ignorable))
                elif stack:
                    uc_skip, ignorable = stack.pop()
            elif char:
                pending_skip = 0
                if char == "*":
                    ignorable = True
                elif not ignorable:
                    if char == "~":
                        out.append("\xa0")
                    elif char in "{}\\":
                        out.append(char)
                    elif char == "_":
                        out.append("-")
            elif word:
                pending_skip = 0
                if word in self._SKIP_DESTINATIONS:
                    ignorable = True
                elif ignorable:
                    pass
                elif word in self._SPECIAL:
                    out.append(self._SPECIAL[word])
                elif word == "uc":
                    uc_skip = int(arg or 1)
                elif word == "u":
                    code = int(arg or 0)
                    out.append(chr(code + 65536 if code < 0 else code))
                    pending_skip = uc_skip
            elif hexcode:
                if pending_skip > 0:
                    pending_skip -= 1
                elif not ignorable:
                    out.append(bytes([int(hexcode, 16)]).decode(codepage, errors="replace"))
            elif tchar:
                if pending_skip > 0:  # \ucN: pula os N caracteres de fallback após \u
                    skipped = min(pending_skip, len(tchar))
                    tchar, pending_skip = tchar[skipped:], pending_skip - skipped
                if tchar and not ignorable:
                    out.append(tchar)

        lines = [re.sub(r"\s*\|\s*$", "", line.strip()) for line in "".join(out).replace("\xa0", " ").splitlines()]
        lines = [line for line in lines if line]
        return "\n\n".join(lines)
