"""
Parser para Arquivos Word Legados (.doc, .dot — Word 97-2003, formato binário OLE/CFB).

Lê o texto pela piece table (estrutura CLX do stream de tabela), como o próprio Word faz.
Também aceita os falsos .doc comuns em intranets: RTF ou HTML salvos com extensão .doc.
"""

import html
import re
import struct
from pathlib import Path
from typing import Dict, Any, List

import olefile

from parsers.base import BaseDocumentParser, InvalidDocumentError, blocks_to_pages, group_paragraphs
from parsers.text_parser import TextDocumentParser

_FIELD_BEGIN, _FIELD_SEP, _FIELD_END = "\x13", "\x14", "\x15"


def extract_word97_text(data: bytes) -> str:
    """Texto do corpo principal (+ notas de rodapé) de um .doc Word 97-2003."""
    try:
        ole = olefile.OleFileIO(data)
    except OSError as exc:
        raise InvalidDocumentError(f"Arquivo OLE corrompido: {exc}") from exc
    with ole:
        if not ole.exists("WordDocument"):
            raise InvalidDocumentError("Arquivo OLE sem conteúdo Word (pode ser planilha ou outro formato)")
        word = ole.openstream("WordDocument").read()
        if len(word) < 0x1AA or struct.unpack_from("<H", word, 0)[0] != 0xA5EC:
            raise InvalidDocumentError("Cabeçalho Word inválido")
        flags = struct.unpack_from("<H", word, 0x0A)[0]
        if flags & 0x0100:
            raise InvalidDocumentError("Documento protegido por senha: remova a senha no Word e anexe de novo")
        n_fib = struct.unpack_from("<H", word, 0x02)[0]
        if n_fib < 101:
            raise InvalidDocumentError("Word 6/95 não suportado: abra no Word e salve como .docx")

        # Posições variáveis do FIB: FibBase(32) | csw | FibRgW | cslw | FibRgLw | cbRgFcLcb | FibRgFcLcb
        csw = struct.unpack_from("<H", word, 32)[0]
        lw_start = 32 + 2 + csw * 2 + 2
        cslw = struct.unpack_from("<H", word, lw_start - 2)[0]
        ccp_text, ccp_ftn = struct.unpack_from("<ii", word, lw_start + 3 * 4)
        fclcb_start = lw_start + cslw * 4 + 2
        fc_clx, lcb_clx = struct.unpack_from("<II", word, fclcb_start + 33 * 8)

        table_name = "1Table" if flags & 0x0200 else "0Table"
        if not ole.exists(table_name):
            raise InvalidDocumentError(f"Stream {table_name} ausente")
        clx = ole.openstream(table_name).read()[fc_clx:fc_clx + lcb_clx]

    # Clx = Prc* (0x01 + cb + grpprl) seguido de Pcdt (0x02 + lcb + PlcPcd)
    pos = 0
    while pos < len(clx) and clx[pos] == 0x01:
        pos += 3 + struct.unpack_from("<H", clx, pos + 1)[0]
    if pos + 5 > len(clx) or clx[pos] != 0x02:
        raise InvalidDocumentError("Tabela de trechos (piece table) não encontrada")
    lcb = struct.unpack_from("<I", clx, pos + 1)[0]
    plc = clx[pos + 5:pos + 5 + lcb]
    n = (len(plc) - 4) // 12
    cps = struct.unpack_from(f"<{n + 1}I", plc, 0)

    wanted = max(ccp_text, 0) + max(ccp_ftn, 0)
    parts: List[str] = []
    total = 0
    for i in range(n):
        fc_raw = struct.unpack_from("<I", plc, (n + 1) * 4 + i * 8 + 2)[0]
        count = cps[i + 1] - cps[i]
        if count <= 0:
            continue
        if fc_raw & 0x40000000:  # fCompressed: texto 8-bit cp1252
            start = (fc_raw & 0x3FFFFFFF) // 2
            piece = word[start:start + count].decode("cp1252", errors="replace")
        else:
            start = fc_raw & 0x3FFFFFFF
            piece = word[start:start + count * 2].decode("utf-16-le", errors="replace")
        parts.append(piece)
        total += count
        if wanted and total >= wanted:
            break
    text = "".join(parts)
    return _clean_word_text(text[:wanted] if wanted else text)


def _clean_word_text(text: str) -> str:
    # Campos: \x13 código \x14 resultado \x15 — mantém só o resultado visível (aninhamento permitido).
    out, stack = [], []
    for ch in text:
        if ch == _FIELD_BEGIN:
            stack.append(False)
        elif ch == _FIELD_SEP and stack:
            stack[-1] = True
        elif ch == _FIELD_END and stack:
            stack.pop()
        elif all(stack):
            out.append(ch)
    text = "".join(out)
    # shortcut: célula vazia seguida de fim de linha vira quebra extra; suficiente para busca/leitura.
    text = text.replace("\x07\x07", "\n").replace("\x07", " | ")
    text = text.replace("\r", "\n").replace("\x0b", "\n").replace("\x0c", "\n")
    text = text.replace("\x1e", "-").replace("\x1f", "").replace("\xa0", " ")
    return re.sub(r"[\x00-\x08\x0e-\x1f]", "", text)


def _html_to_text(raw: bytes) -> str:
    charset = re.search(rb'charset=["\']?([\w-]+)', raw[:4096], re.IGNORECASE)
    encoding = charset.group(1).decode("ascii") if charset else "utf-8"
    try:
        markup = raw.decode(encoding, errors="replace")
    except LookupError:
        markup = raw.decode("utf-8", errors="replace")
    markup = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", markup)
    markup = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", markup)
    markup = re.sub(r"(?i)</t[dh]>", " | ", markup)
    return html.unescape(re.sub(r"<[^>]+>", "", markup))


class DocDocumentParser(BaseDocumentParser):
    def __init__(self):
        self._text_fallback = TextDocumentParser()

    def parse(self, file_path: Path) -> Dict[str, Any]:
        raw_bytes = file_path.read_bytes()
        head = raw_bytes[:2048].lstrip()

        if head.startswith(b"{\\rtf"):
            from parsers.rtf_parser import RTFDocumentParser
            return RTFDocumentParser().parse(file_path)
        if raw_bytes.startswith(olefile.MAGIC):
            extracted_text = extract_word97_text(raw_bytes)
        elif re.search(rb"(?i)<html|<body|<\?xml", head):
            extracted_text = _html_to_text(raw_bytes)
        else:
            raise InvalidDocumentError(
                f"{file_path.name} não é um documento Word reconhecido (esperado Word 97-2003, RTF ou HTML)"
            )

        paragraphs: List[str] = [p.strip() for p in extracted_text.splitlines() if p.strip()]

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
