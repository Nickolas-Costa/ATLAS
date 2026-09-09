"""Gerentes de entidades com heranca (POO).

BaseManager concentra validacao e erros; cada entidade (ex: glossario)
herda e implementa apenas o acesso a dados. Novas entidades editaveis
(Favoritos, Colecoes, presets de IA) devem herdar daqui em vez de
espalhar validacao pelos handlers.
"""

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
        if not re.fullmatch(r"[\w .()\-/À-ÿ]+", text):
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
