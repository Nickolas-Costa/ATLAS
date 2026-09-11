"""Ferramentas determinísticas de texto (rodam sem IA, offline, testáveis).

Normalizador de matrícula: recebe texto potencialmente corrompido e devolve
a forma canônica aceita nos fluxos (maiúsculas, sem caracteres especiais,
espaços colapsados), relatando o que foi removido.
"""

import re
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


# Caracteres mantidos na forma canônica (letras, dígitos e separadores válidos).
_ALLOWED_RE = re.compile(r"[^A-Z0-9.\-/]")
_SPACE_RE = re.compile(r"\s+")


def normalize_matricula(text) -> NormalizationResult:
    """Limpeza determinística de matrícula (sem IA, sem rede)."""
    original = str(text or "")
    upper = original.upper()
    removed = sorted({c for c in upper if _ALLOWED_RE.search(c) and not c.isspace()})
    kept = "".join(c for c in upper if not _ALLOWED_RE.search(c) or c.isspace())
    normalized = _SPACE_RE.sub(" ", kept).strip(" .-/")
    if not normalized:
        raise ValueError("Texto sem conteúdo aproveitável para matrícula")
    return NormalizationResult(
        original=original,
        normalized=normalized,
        removed_chars=removed,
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
