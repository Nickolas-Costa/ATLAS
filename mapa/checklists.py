"""Checklists do Mapa: documentos da biblioteca vinculados a um programa (MCMV, Pró-Cotista, SBPE, EGI).

O vínculo é pela categoria (friendly_name), que se mantém entre versões: ao anexar uma nova
versão do checklist, o Mapa passa a mostrar os itens dela sem nenhum outro passo. O texto dos
checklists fica só nos dados locais do usuário; aqui há apenas o extrator.
"""

import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

PROGRAMS = [
    ("mcmv", "Minha Casa, Minha Vida"),
    ("pro_cotista", "Pró-Cotista"),
    ("sbpe", "SBPE"),
    ("egi", "Real Fácil (EGI)"),
]
PROGRAM_IDS = {p for p, _ in PROGRAMS}

# "( ) Sim" ou "( ) Sim, se aplicável" na última coluna de uma linha de tabela.
_ITEM_MARK = re.compile(r"^\(\s*\)\s*Sim(?P<cond>\s*,\s*se\s+aplic[áa]vel)?\s*$", re.I)
_NOT_APPLICABLE = re.compile(r"^\(\s*\)\s*N[ãa]o\s+se\s+aplica\s*$", re.I)


def _strip_overlap(prev: str, nxt: str) -> str:
    """Trechos vizinhos repetem o fim do anterior (CHUNK_OVERLAP): devolve só o que é novo."""
    probe = nxt[:40]
    if len(probe) < 20:
        return nxt
    pos = prev.rfind(probe)
    while pos >= 0 and pos >= len(prev) - 3000:
        if nxt.startswith(prev[pos:]):
            return nxt[len(prev) - pos:]
        pos = prev.rfind(probe, 0, pos)
    return nxt


def join_chunks(chunks: List[Dict]) -> str:
    """Texto corrido do documento, na ordem dos trechos, sem a sobreposição."""
    out, prev, prev_page = [], "", None
    for ch in chunks:
        text = ch.get("content") or ""
        page = ch.get("page_number") or 1
        if page == prev_page:
            out.append(_strip_overlap(prev, text))  # continua no meio da linha
        else:
            out.append(("\n" if out else "") + text)
        prev, prev_page = text, page
    return "".join(out)


# Dossiê em matriz: cada item tem uma coluna "X"/"-" por linha de crédito, nesta ordem.
# shortcut: ordem fixa das colunas (é a de todos os dossiês vistos); ler do cabeçalho se surgir outra.
MATRIX_COLUMNS = ["mcmv", "sbpe", "recursos_livres", "pro_cotista"]
_MATRIX_HEADER = re.compile(r"PMCMV|FGTS|SBPE|SPBE|COTISTA|RECURSOS|LIVRES", re.I)
_MARK = re.compile(r"^[Xx-]$")


def extract_matrix(text: str, program: str) -> List[Dict]:
    """Itens marcados com "X" na coluna do programa, agrupados pelos cabeçalhos da matriz."""
    if program not in MATRIX_COLUMNS:
        return []
    col = MATRIX_COLUMNS.index(program)
    groups: List[Dict] = []
    title, pending = "Geral", ""
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if "|" not in line:
            continue
        cells = [c.strip() for c in line.split("|")]
        marks = cells[-4:] if len(cells) >= 5 else []
        if len(marks) == 4 and all(_MARK.match(m) for m in marks):
            parts = [c for c in cells[:-4] if c]
            if parts and parts[0].isdigit():
                parts = parts[1:]
            item = " ".join(filter(None, [pending, " ".join(parts)])).lstrip("▪•- ").strip()
            pending = ""
            if item and marks[col].upper() == "X":
                group = next((g for g in groups if g["title"] == title), None)
                if group is None:
                    group = {"title": title, "items": []}
                    groups.append(group)
                if all(i["text"] != item for i in group["items"]):
                    group["items"].append({"text": item, "conditional": False})
        elif len(cells) == 2 and cells[0].isdigit():
            pending = cells[1]  # item cujo texto continua na linha seguinte, junto das marcas
        elif any(_MATRIX_HEADER.search(c) for c in cells[1:]):
            first = cells[0]
            if first and not _MATRIX_HEADER.fullmatch(first.replace("/", "")):
                title = first.rstrip("/ ").strip()
            pending = ""
    return groups


def extract_items(text: str, program: Optional[str] = None) -> List[Dict]:
    """Grupos e itens do checklist. Formato matriz (X/- por programa) quando houver; senão
    a tabela de marcar: "Grupo | Ok" abre um grupo e "Item | ( ) Sim" é um item."""
    if program:
        matrix = extract_matrix(text, program)
        if matrix:
            return matrix
    groups: List[Dict] = []
    current: Optional[Dict] = None
    seen = set()
    for raw in text.splitlines():
        line = " ".join(raw.split())  # também troca espaços especiais (U+2002) por espaço comum
        if not line or _NOT_APPLICABLE.match(line) or "|" not in line:
            continue
        cells = [c.strip() for c in line.split("|") if c.strip()]
        if not cells:
            continue
        if cells[-1].lower() == "ok" and len(cells) >= 2:
            title = cells[0]
            current = next((g for g in groups if g["title"] == title), None)
            if current is None:
                current = {"title": title, "items": []}
                groups.append(current)
            continue
        mark = _ITEM_MARK.match(cells[-1])
        if not mark or len(cells) < 2:
            continue
        item = " | ".join(cells[:-1])
        if current is None:
            current = {"title": "Geral", "items": []}
            groups.append(current)
        key = (current["title"], item.lower())
        if key in seen:
            continue
        seen.add(key)
        current["items"].append({"text": item, "conditional": bool(mark.group("cond"))})
    return [g for g in groups if g["items"]]


class ChecklistLinks:
    """Programa → categoria da biblioteca, na mesma base SQLite do app."""

    def __init__(self, db_path: Path):
        self.db_path = db_path
        with self._conn() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS mapa_checklist_links ("
                "program TEXT PRIMARY KEY, category TEXT NOT NULL, updated_at TEXT NOT NULL)"
            )

    @contextmanager
    def _conn(self):
        # "with sqlite3.connect()" só confirma a transação; aqui também fecha (no Windows o arquivo fica preso).
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        try:
            conn.execute("PRAGMA busy_timeout = 5000")
            with conn:
                yield conn
        finally:
            conn.close()

    def all(self) -> Dict[str, str]:
        with self._conn() as conn:
            return dict(conn.execute("SELECT program, category FROM mapa_checklist_links").fetchall())

    def set(self, program: str, category: Optional[str]) -> None:
        if program not in PROGRAM_IDS:
            raise ValueError("Programa desconhecido")
        with self._conn() as conn:
            if category:
                conn.execute(
                    "INSERT INTO mapa_checklist_links (program, category, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(program) DO UPDATE SET category = excluded.category, updated_at = excluded.updated_at",
                    (program, category, datetime.now().isoformat(timespec="seconds")),
                )
            else:
                conn.execute("DELETE FROM mapa_checklist_links WHERE program = ?", (program,))


def list_checklists(db) -> List[Dict]:
    """Estado de cada programa: categoria vinculada, versão vigente e itens extraídos dela."""
    links = ChecklistLinks(db.db_path).all()
    result = []
    for program, label in PROGRAMS:
        category = links.get(program)
        entry = {"program": program, "label": label, "category": category, "doc": None, "groups": [], "total": 0}
        doc = db.find_latest_by_friendly_name_or_code(category) if category else None
        if doc:
            groups = extract_items(join_chunks(db.get_chunks_by_doc(doc.doc_id)), program)
            entry.update(
                doc={"code": doc.code, "friendly_name": doc.friendly_name,
                     "version_label": doc.version_label, "effective_date": doc.effective_date},
                groups=groups,
                total=sum(len(g["items"]) for g in groups),
            )
        result.append(entry)
    return result


def link(db, program: str, category: Optional[str]) -> List[Dict]:
    category = (category or "").strip()[:200] or None
    if category and not db.find_latest_by_friendly_name_or_code(category):
        raise ValueError("Documento não encontrado na biblioteca")
    ChecklistLinks(db.db_path).set(program, category)
    return list_checklists(db)
