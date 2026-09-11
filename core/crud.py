"""Gerentes de entidades com heranca (POO).

BaseManager concentra validacao e erros; cada entidade (ex: glossario)
herda e implementa apenas o acesso a dados. Novas entidades editaveis
(Favoritos, Colecoes, presets de IA) devem herdar daqui em vez de
espalhar validacao pelos handlers.
"""

import math
import re
from typing import Any, Dict, List, Optional


class CrudError(ValueError):
    """Erro de validacao/regra de negocio das entidades editaveis."""


class BaseManager:
    """Pai das entidades editaveis: validacao e normalizacao comuns."""

    NAME_LIMIT = 80
    TEXT_LIMIT = 500

    def __init__(self, db):
        self.db = db

    @staticmethod
    def clean_label(value: Any, field: str, limit: int = 80) -> str:
        text = str(value or "").strip()
        if not text:
            raise CrudError(f"{field} não pode ser vazio")
        if len(text) > limit:
            raise CrudError(f"{field} excede o limite de {limit} caracteres")
        if not re.fullmatch(r"[\w .()\-/,À-ÿ]+", text):
            raise CrudError(f"{field} contém caracteres inválidos")
        if any(sep in text for sep in ("/", "\\")):
            raise CrudError(f"{field} inválido")
        return text

    @staticmethod
    def clean_text(value: Any, field: str, limit: int = 500) -> str:
        text = str(value or "").strip()
        if not text:
            raise CrudError(f"{field} não pode ser vazio")
        if len(text) > limit:
            raise CrudError(f"{field} excede o limite de {limit} caracteres")
        return text


class GlossaryManager(BaseManager):
    """Filho: CRUD do glossário operacional (sigla -> definição)."""

    TERM_LIMIT = 40

    def list(self) -> Dict[str, str]:
        return self.db.list_glossary()

    def add(self, term: str, definition: str, category: str = "Geral") -> Dict[str, str]:
        clean_term = self.clean_label(term, "Sigla", self.TERM_LIMIT).upper()
        clean_def = self.clean_text(definition, "Definição")
        clean_cat = self.clean_label(category or "Geral", "Categoria", 40)
        self.db.add_glossary_term(clean_term, clean_def, clean_cat)
        return {"term": clean_term, "definition": clean_def}

    def update(
        self,
        term: str,
        new_term: Optional[str] = None,
        definition: Optional[str] = None,
    ) -> Dict[str, str]:
        clean_term = self.clean_label(term, "Sigla", self.TERM_LIMIT).upper()
        target = (
            self.clean_label(new_term, "Sigla", self.TERM_LIMIT).upper()
            if new_term
            else clean_term
        )
        clean_def = (
            self.clean_text(definition, "Definição") if definition is not None else None
        )
        return self.db.update_glossary_term(clean_term, target, clean_def)

    def delete(self, term: str) -> bool:
        clean_term = self.clean_label(term, "Sigla", self.TERM_LIMIT).upper()
        return self.db.delete_glossary_term(clean_term)

    def bulk(self) -> List[Dict[str, str]]:
        return [
            {"term": term, "definition": definition}
            for term, definition in self.list().items()
        ]


class ProfessionsManager(BaseManager):
    """Filho: profissões aceitas + sugestão da mais próxima (offline)."""

    NAME_LIMIT = 120
    CATEGORIES = ("formal", "informal")

    def __init__(self, db, embedder=None):
        super().__init__(db)
        self._embedder = embedder

    @property
    def embedder(self):
        if self._embedder is None:
            from core.embedder import LocalEmbedder

            self._embedder = LocalEmbedder()
        return self._embedder

    @staticmethod
    def _cosine(vec_a: List[float], vec_b: List[float]) -> float:
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return max(0.0, min(1.0, dot / (norm_a * norm_b)))

    def _clean_category(self, category: Any) -> str:
        clean = str(category or "formal").strip().lower()
        if clean not in self.CATEGORIES:
            raise CrudError("Categoria deve ser 'formal' ou 'informal'")
        return clean

    def list(self) -> List[Dict[str, Any]]:
        return self.db.list_professions()

    def ensure_seeded(self, seed_path) -> int:
        """Popula a lista oficial uma única vez (nunca toca em lista editada)."""
        import json
        from pathlib import Path as _Path

        if self.list():
            return 0
        seed_path = _Path(seed_path)
        if not seed_path.is_file():
            return 0
        try:
            data = json.loads(seed_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return 0
        added = 0
        for category in ("formal", "informal"):
            for entry in data.get(category, []) or []:
                    try:
                        self.add(
                            entry.get("name", ""),
                            category,
                            keywords="",
                            code=str(entry.get("code", "")),
                            synonyms=", ".join(entry.get("synonyms", []) or []),
                            source="official",
                        )
                        added += 1
                    except ValueError:
                        continue
        return added

    def add(self, name: str, category: Any = "formal", keywords: Any = "",
            code: Any = "", synonyms: Any = "", source: str = "user") -> Dict[str, Any]:
        clean_name = self.clean_label(name, "Profissão", self.NAME_LIMIT)
        clean_cat = self._clean_category(category)
        clean_kw = self.clean_text(keywords, "Palavras-chave", 500) if str(keywords or "").strip() else ""
        clean_code = re.sub(r"[^0-9]", "", str(code or ""))[:20]
        clean_syn = self.clean_text(synonyms, "Sinônimos", 2000) if str(synonyms or "").strip() else ""
        clean_source = "official" if source == "official" else "user"
        prof_id = self.db.add_profession(clean_name, clean_cat, clean_kw, clean_code, clean_syn, clean_source)
        return {"prof_id": prof_id, "name": clean_name, "category": clean_cat,
                "keywords": clean_kw, "code": clean_code, "synonyms": clean_syn,
                "source": clean_source}

    def restore_defaults(self, seed_path) -> Dict[str, int]:
        """Remove as do usuário e repõe as oficiais faltantes."""
        removed = self.db.restore_professions_official().get("removed_user", 0)
        have = {(p["name"], p["category"]) for p in self.list()}
        import json
        from pathlib import Path as _Path

        added = 0
        seed_path = _Path(seed_path)
        if seed_path.is_file():
            try:
                data = json.loads(seed_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
            for category in ("formal", "informal"):
                for entry in data.get(category, []) or []:
                    key = (str(entry.get("name", "")).strip().upper(), category)
                    if key in have:
                        continue
                    try:
                        self.add(
                            entry.get("name", ""), category, keywords="",
                            code=str(entry.get("code", "")),
                            synonyms=", ".join(entry.get("synonyms", []) or []),
                            source="official",
                        )
                        added += 1
                    except ValueError:
                        continue
        return {"removed_user": removed, "restored_official": added}

    def update(
        self,
        prof_id: Any,
        name: Optional[str] = None,
        category: Optional[Any] = None,
        keywords: Optional[Any] = None,
        code: Optional[Any] = None,
        synonyms: Optional[Any] = None,
    ) -> Dict[str, Any]:
        try:
            pid = int(prof_id)
        except (TypeError, ValueError) as exc:
            raise CrudError("prof_id inválido") from exc
        current = next((p for p in self.list() if p["prof_id"] == pid), None)
        if current is None:
            raise CrudError("Profissão não encontrada")
        clean_name = self.clean_label(name, "Profissão", self.NAME_LIMIT) if name else current["name"]
        clean_cat = self._clean_category(category) if category else current["category"]
        clean_kw = (
            self.clean_text(keywords, "Palavras-chave", 500)
            if keywords is not None
            else (current.get("keywords") or "")
        )
        clean_code = (
            re.sub(r"[^0-9]", "", str(code))[:20]
            if code is not None else (current.get("code") or "")
        )
        clean_syn = (
            self.clean_text(synonyms, "Sinônimos", 2000)
            if synonyms is not None
            else (current.get("synonyms") or "")
        )
        return self.db.update_profession(pid, clean_name, clean_cat, clean_kw, clean_code, clean_syn)

    def delete(self, prof_id: Any) -> bool:
        try:
            pid = int(prof_id)
        except (TypeError, ValueError) as exc:
            raise CrudError("prof_id inválido") from exc
        return self.db.delete_profession(pid)

    @staticmethod
    def _common_prefix(a: str, b: str) -> int:
        count = 0
        for x, y in zip(a, b):
            if x != y:
                break
            count += 1
        return count

    def match(self, description: Any, top_k: int = 3, category: Any = None) -> List[Dict[str, Any]]:
        """Sugere as ocupações mais próximas (determinístico; filtra por categoria)."""
        text = str(description or "").strip()
        if not text:
            raise CrudError("Descreva a profissão/ocupação")
        entries = self.list()
        wanted = str(category or "").strip().lower()
        if wanted in ("formal", "informal"):
            entries = [e for e in entries if e["category"] == wanted]
        if not entries:
            raise CrudError("Lista de ocupações vazia — adicione primeiro")
        try:
            top_k = max(1, min(5, int(top_k or 3)))
        except (TypeError, ValueError):
            top_k = 3
        query_vec = self.embedder.embed_text(text)
        words = {w for w in re.findall(r"\w+", text.lower()) if len(w) > 2}
        scored = []
        for entry in entries:
            hay = f"{entry['name']} {entry.get('keywords') or ''} {entry.get('synonyms') or ''}"
            sim = self._cosine(query_vec, self.embedder.embed_text(hay))
            hay_words = set(re.findall(r"\w+", hay.lower()))
            hits = sorted(words & hay_words)
            # Radicais: variante de gênero/plural ("cabeleireira" casa "cabeleireiro").
            stems = sorted({
                w for w in words
                if w not in hay_words and any(
                    self._common_prefix(w, h) >= 6 for h in hay_words if len(h) > 4
                )
            })
            boost = min(0.4, 0.1 * (len(hits) + len(stems)))
            score = round(max(0.0, min(1.0, sim + boost)), 3)
            scored.append({
                "prof_id": entry["prof_id"],
                "name": entry["name"],
                "category": entry["category"],
                "score": score,
                "matched": (hits + [s + "…" for s in stems])[:6],
            })
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]
