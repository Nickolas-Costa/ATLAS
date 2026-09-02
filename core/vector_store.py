"""
Banco Vetorial Embutido e 100% Offline com Exclusão Total e Imediata de Versões Anteriores
"""

import json
import math
from typing import List, Dict, Any, Tuple
from pathlib import Path
import config
from core.models import DocumentChunk
from core.embedder import LocalEmbedder

class LocalVectorStore:
    def __init__(self, index_path: Path = config.VECTOR_INDEX_PATH):
        self.index_path = index_path
        self.embedder = LocalEmbedder()
        self.vectors: Dict[str, List[float]] = {}  # chunk_id -> vector
        self.metadata: Dict[str, Dict[str, Any]] = {} # chunk_id -> chunk metadata dict
        self._load_index()

    def _load_index(self):
        if self.index_path.exists():
            try:
                with open(self.index_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.vectors = data.get("vectors", {})
                    self.metadata = data.get("metadata", {})
            except Exception as e:
                print(f"[VectorStore] Aviso ao carregar índice: {e}")
                self.vectors = {}
                self.metadata = {}

    def save_index(self):
        try:
            with open(self.index_path, "w", encoding="utf-8") as f:
                json.dump({
                    "vectors": self.vectors,
                    "metadata": self.metadata
                }, f, ensure_ascii=False)
        except Exception as e:
            print(f"[VectorStore] Erro ao salvar índice: {e}")

    def add_chunks(self, chunks: List[DocumentChunk]):
        texts = [f"{c.friendly_name} {c.doc_code} {c.section_title}\n{c.content}" for c in chunks]
        embeddings = self.embedder.embed_batch(texts)

        for chunk, emb in zip(chunks, embeddings):
            self.vectors[chunk.chunk_id] = emb
            self.metadata[chunk.chunk_id] = chunk.to_dict()

        self.save_index()

    def purge_document_vectors(self, doc_id: str):
        """Exclui de forma total e imediata todos os vetores e metadados do documento antigo."""
        to_delete = [cid for cid, meta in self.metadata.items() if meta.get("doc_id") == doc_id]
        for cid in to_delete:
            self.vectors.pop(cid, None)
            self.metadata.pop(cid, None)
        self.save_index()
        print(f"[VectorStore] Exclusão total concluída: {len(to_delete)} chunks eliminados da memória/disco.")

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        dot_product = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot_product / (norm_a * norm_b)

    def search(
        self,
        query: str,
        top_k: int = config.TOP_K_CHUNKS,
        only_active: bool = True,
        friendly_filter: str = None
    ) -> List[Tuple[Dict[str, Any], float]]:
        if not self.vectors:
            return []

        query_vec = self.embedder.embed_text(query)
        scored_results: List[Tuple[Dict[str, Any], float]] = []
        query_words = set(query.lower().split())

        for chunk_id, vec in self.vectors.items():
            meta = self.metadata.get(chunk_id, {})

            if only_active and not meta.get("is_active", True):
                continue

            if friendly_filter:
                f_name = meta.get("friendly_name", "").upper()
                c_name = meta.get("doc_code", "").upper()
                if friendly_filter.upper() not in f_name and friendly_filter.upper() not in c_name:
                    continue

            # Similaridade Vetorial Densa
            cos_sim = self._cosine_similarity(query_vec, vec)

            # Boost de Correspondência Exata
            content_lower = meta.get("content", "").lower()
            section_lower = meta.get("section_title", "").lower()
            friendly_lower = meta.get("friendly_name", "").lower()
            code_lower = meta.get("doc_code", "").lower()

            exact_match_boost = 0.0
            for w in query_words:
                if len(w) > 2:
                    if w in friendly_lower:
                        exact_match_boost += 0.25
                    if w in code_lower:
                        exact_match_boost += 0.20
                    if w in section_lower:
                        exact_match_boost += 0.12
                    if w in content_lower:
                        exact_match_boost += 0.06

            final_score = cos_sim + min(exact_match_boost, 0.40)
            scored_results.append((meta, final_score))

        scored_results.sort(key=lambda x: x[1], reverse=True)
        return scored_results[:top_k]
