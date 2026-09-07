"""
Recuperador Híbrido e Motor do Atlas Search (busca instantânea local)
"""

from typing import List, Dict, Any, Tuple
import config
from core.database import DatabaseManager
from core.vector_store import LocalVectorStore

class HybridRetriever:
    def __init__(self, db: DatabaseManager, vector_store: LocalVectorStore):
        self.db = db
        self.vector_store = vector_store

    def expand_query_with_glossary(self, query: str) -> str:
        expanded_parts = [query]
        words = query.upper().split()
        for w in words:
            clean_w = w.strip(".,;:?!()[]")
            if clean_w in config.ATLAS_GLOSSARY:
                expanded_parts.append(f"({config.ATLAS_GLOSSARY[clean_w]})")
        return " ".join(expanded_parts)

    def retrieve(
        self,
        query: str,
        top_k: int = config.TOP_K_CHUNKS,
        only_active: bool = True,
        friendly_filter: str = None,
        min_similarity: float = LocalVectorStore.DEFAULT_MIN_SIMILARITY
    ) -> List[Tuple[Dict[str, Any], float]]:
        expanded_query = self.expand_query_with_glossary(query)
        results = self.vector_store.search(
            query=expanded_query,
            top_k=top_k,
            only_active=only_active,
            friendly_filter=friendly_filter,
            min_similarity=min_similarity
        )
        return results

    def instant_search(self, term: str, limit: int = 15) -> Dict[str, Any]:
        """
        Busca rápida tipo Google:
        - Prioridade 1: Normativos cujo Nome Amigável ou Código contêm o termo.
        - Prioridade 2: Itens e parágrafos onde o termo ocorre textualmente.
        """
        if not term.strip():
            return {"primary_matches": [], "snippet_matches": []}

        term_clean = term.strip().lower()
        all_matches = self.db.search_all_text_chunks(term_clean, limit=limit)

        primary = []
        snippets = []
        seen_primary_codes = set()

        for m in all_matches:
            f_name = m.get("friendly_name", "")
            code = m.get("doc_code", "")

            if (term_clean in f_name.lower() or term_clean in code.lower()) and code not in seen_primary_codes:
                seen_primary_codes.add(code)
                primary.append({
                    "friendly_name": f_name,
                    "doc_code": code,
                    "doc_title": m.get("doc_title", ""),
                    "version_label": m.get("version_label", ""),
                    "page_number": m.get("page_number", 1)
                })

            # Destaca ocorrência no texto
            content = m.get("content", "")
            idx = content.lower().find(term_clean)
            start_snip = max(0, idx - 60)
            end_snip = min(len(content), idx + 140)
            snip_text = content[start_snip:end_snip]
            if start_snip > 0:
                snip_text = "..." + snip_text
            if end_snip < len(content):
                snip_text = snip_text + "..."

            snippets.append({
                "friendly_name": f_name,
                "doc_code": code,
                "section_title": m.get("section_title", ""),
                "page_number": m.get("page_number", 1),
                "snippet": snip_text
            })

        return {
            "query": term,
            "primary_matches": primary,
            "snippet_matches": snippets
        }
