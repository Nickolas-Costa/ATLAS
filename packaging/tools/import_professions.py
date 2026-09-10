"""Importa listas brutas de profissões (HTML <option>) para seed_data/professions.json.

Uso:
    python packaging/tools/import_professions.py <formais.txt> <informais.txt>

Extrai (código, nome), gera sinônimos a partir dos grupos (ex: "CABELEIREIRO
BARBEIRO ..." -> cabeleireiro, barbeiro, ...) e grava o JSON versionado.
Os TXTs de origem devem ser apagados após a importação (não vão para o repo).
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "seed_data" / "professions.json"

OPTION_RE = re.compile(r'<option\s+value="(\d+)">([^<]+)</option>', re.IGNORECASE)

# Conectores e genéricos que não viram sinônimo.
STOPWORDS = frozenset("""
A O AS OS UM UMA UNS UMAS
DE DA DO DAS DOS EM NO NA NOS NAS
PARA COM SEM POR QUE COMO OU
EXCETO ASSEMELHADO ASSEMELHADOS GERAL GERAIS DEMAIS
PROFISSIONAL PROFISSIONAIS E DEMAIS
""".split())


def parse_options(path: Path):
    text = path.read_text(encoding="utf-8", errors="replace")
    entries = []
    seen = set()
    for code, name in OPTION_RE.findall(text):
        name = re.sub(r"\s+", " ", name).strip().upper()
        if not name or name in seen:
            continue
        seen.add(name)
        entries.append({"code": code, "name": name, "synonyms": synonyms_of(name)})
    return entries


def synonyms_of(name: str):
    words = re.findall(r"[A-ZÀ-ÿ0-9]+", name.upper())
    return sorted({w for w in words if len(w) > 2 and w not in STOPWORDS})


def main(argv) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    formal = parse_options(Path(argv[1]))
    informal = parse_options(Path(argv[2]))
    if not formal or not informal:
        print("ERRO: nenhuma profissão extraída; confira os arquivos.")
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(
        json.dumps({"formal": formal, "informal": informal}, ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    print(f"OK: {len(formal)} formais + {len(informal)} informais em {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
