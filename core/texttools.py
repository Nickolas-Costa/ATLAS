"""Ferramentas determinísticas de texto (rodam sem IA, offline, testáveis).

Ajeitar texto: transliterar acentos (ç->c, á->a, º->O), remover apenas o que
quebra os fluxos (barras invertidas, chaves, controles, UTF-8 problemático)
e preservar caixa original + pontuação padrão (. , ; : / - etc.).
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import List


@dataclass
class NormalizationResult:
    original: str
    normalized: str
    removed_chars: List[str]
    removed_count: int

    def to_dict(self):
        return {
            "original": self.original,
            "normalized": self.normalized,
            "removed_chars": self.removed_chars,
            "removed_count": self.removed_count,
        }


# Sem decomposição NFKD: mapeamento direto para o ASCII pedido.
_MANUAL_MAP = {
    "º": "O",
    "ª": "A",
    "°": "o",
    "ß": "ss",
    "ẞ": "SS",
    "æ": "ae",
    "Æ": "AE",
    "œ": "oe",
    "Œ": "OE",
    "ø": "o",
    "Ø": "O",
    "ł": "l",
    "Ł": "L",
    "đ": "d",
    "Đ": "D",
    "þ": "th",
    "Þ": "TH",
    "ð": "d",
    "Ð": "D",
    "ñ": "n",
    "Ñ": "N",
}

# Pontuação padrão preservada (o resto cai fora).
_PUNCT_KEEP = set(".,;:/?-_()[]+=$!?'\"&*% ")

_STRIP_ENDS = " \t\r\n.,;-_/:@"


def _transliterate_char(char: str) -> str:
    if char in _MANUAL_MAP:
        return _MANUAL_MAP[char]
    if char.isascii():
        return char
    decomposed = unicodedata.normalize("NFKD", char)
    base = "".join(c for c in decomposed if not unicodedata.combining(c))
    return base


def normalize_matricula(text) -> NormalizationResult:
    """Limpeza determinística preservando caixa e pontuação padrão."""
    original = str(text or "")
    out_parts: List[str] = []
    removed: List[str] = []
    for char in original:
        if char.isspace():
            out_parts.append(" ")
            continue
        translit = _transliterate_char(char)
        kept = "".join(c for c in translit if c.isascii() and (c.isalnum() or c in _PUNCT_KEEP))
        dropped = "".join(c for c in translit if not (c.isascii() and (c.isalnum() or c in _PUNCT_KEEP)))
        for gone in dropped:
            if gone not in removed:
                removed.append(gone)
        if not kept and not translit.strip():
            if char not in removed:
                removed.append(char)
        out_parts.append(kept)
    normalized = re.sub(r"\s+", " ", "".join(out_parts)).strip(_STRIP_ENDS).strip()
    if not normalized:
        raise ValueError("Texto sem conteúdo aproveitável para matrícula")
    return NormalizationResult(
        original=original,
        normalized=normalized,
        removed_chars=sorted(removed),
        removed_count=len(removed),
    )


def preservation_check(source: str, result: str) -> dict:
    """Verifica que nada se perdeu: multiconjunto alfanumérico preservado."""
    def signature(text: str) -> str:
        return "".join(sorted(c for c in text.upper() if c.isalnum()))

    src_sig = signature(source)
    res_sig = signature(result)
    missing = len(src_sig) - len(res_sig)
    return {
        "preserved": res_sig == src_sig,
        "source_alnum": len(src_sig),
        "result_alnum": len(res_sig),
        "missing": max(0, missing),
    }
