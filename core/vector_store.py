"""
Banco Vetorial Embutido e 100% Offline com Exclusão Total e Imediata de Versões Anteriores
"""

import json
import math
import os
import tempfile
import threading
from typing import List, Dict, Any, Tuple
from pathlib import Path
import config
from core.models import DocumentChunk
from core.embedder import LocalEmbedder

class LocalVectorStore:
    INDEX_FORMAT_VERSION = 2
    DEFAULT_MIN_SIMILARITY = getattr(config, "SIMILARITY_THRESHOLD", 0.35)

    def __init__(self, index_path: Path = config.VECTOR_INDEX_PATH):
        self.index_path = Path(index_path)
        self.embedder = LocalEmbedder()
        self.vectors: Dict[str, List[float]] = {}  # chunk_id -> vector
        self.metadata: Dict[str, Dict[str, Any]] = {} # chunk_id -> chunk metadata dict
        self._lock = threading.RLock()
        self._load_index()

    def _load_index(self):
        if self.index_path.exists():
            with open(self.index_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            vectors = data.get("vectors", {})
            metadata = data.get("metadata", {})
            if not isinstance(vectors, dict) or not isinstance(metadata, dict):
                raise ValueError("Índice vetorial inválido: vectors/metadata devem ser objetos")

            index_info = data.get("index_info", {})
            format_version = index_info.get("format_version")
            if format_version is not None and format_version != self.INDEX_FORMAT_VERSION:
                raise ValueError(f"Versão de formato do índice não suportada: {format_version}")
            stored_dimension = index_info.get("dimension")
            if stored_dimension is None and vectors:
                stored_dimension = len(next(iter(vectors.values())))
            if stored_dimension is not None and int(stored_dimension) != self.embedder.output_dimension:
                raise ValueError(
                    "Índice vetorial incompatível: dimensão "
                    f"{stored_dimension}, modelo atual {self.embedder.output_dimension}"
                )
            stored_model = index_info.get("model_id")
            if stored_model and stored_model != self.embedder.model_id:
                raise ValueError(
                    f"Índice vetorial incompatível: modelo {stored_model}, atual {self.embedder.model_id}"
                )
            for chunk_id, vector in vectors.items():
                if (
                    not isinstance(vector, list)
                    or len(vector) != self.embedder.output_dimension
                    or any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in vector)
                ):
                    raise ValueError(f"Vetor {chunk_id} possui dimensão incompatível")
            if set(vectors) != set(metadata):
                raise ValueError("Índice vetorial inválido: vetores e metadados não correspondem")
            self.vectors = vectors
            self.metadata = metadata

    def _index_payload(self, vectors, metadata):
        return {
            "index_info": {
                "format_version": self.INDEX_FORMAT_VERSION,
                "model_id": self.embedder.model_id,
                "dimension": self.embedder.output_dimension,
            },
            "vectors": vectors,
            "metadata": metadata,
        }

    def _write_index(self, vectors, metadata):
        if not self.index_path.parent.exists():
            raise FileNotFoundError(f"Diretório do índice não existe: {self.index_path.parent}")
        temp_path = None
        try:
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{self.index_path.name}.", suffix=".tmp", dir=self.index_path.parent
            )
            temp_path = Path(temp_name)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self._index_payload(vectors, metadata), f, ensure_ascii=False)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, self.index_path)
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

    def save_index(self):
        with self._lock:
            self._write_index(self.vectors, self.metadata)

    def prepare_replacement(self, old_doc_id: str, chunks: List[DocumentChunk]):
        texts = [f"{c.friendly_name} {c.doc_code} {c.section_title}\n{c.content}" for c in chunks]
        embeddings = self.embedder.embed_batch(texts)
        if len(embeddings) != len(chunks):
            raise ValueError("Quantidade de embeddings difere da quantidade de chunks")

        vectors = {cid: vec for cid, vec in self.vectors.items() if self.metadata.get(cid, {}).get("doc_id") != old_doc_id}
        metadata = {cid: meta for cid, meta in self.metadata.items() if meta.get("doc_id") != old_doc_id}
        for chunk, embedding in zip(chunks, embeddings):
            if (
                not isinstance(embedding, list)
                or len(embedding) != self.embedder.output_dimension
                or any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in embedding)
            ):
                raise ValueError(f"Embedding de {chunk.chunk_id} possui dimensão incompatível")
            vectors[chunk.chunk_id] = embedding
            metadata[chunk.chunk_id] = chunk.to_dict()
        return vectors, metadata

    def commit_state(self, state):
        vectors, metadata = state
        with self._lock:
            self._write_index(vectors, metadata)
            self.vectors = vectors
            self.metadata = metadata

    def snapshot(self):
        with self._lock:
            return dict(self.vectors), dict(self.metadata)

    def add_chunks(self, chunks: List[DocumentChunk]):
        self.commit_state(self.prepare_replacement("", chunks))

    def purge_document_vectors(self, doc_id: str):
        """Exclui de forma total e imediata todos os vetores e metadados do documento antigo."""
        to_delete = [cid for cid, meta in self.metadata.items() if meta.get("doc_id") == doc_id]
        self.commit_state(self.prepare_replacement(doc_id, []))
        print(f"[VectorStore] Exclusão total concluída: {len(to_delete)} chunks eliminados da memória/disco.")

    def _cosine_similarity(self, vec_a: List[float], vec_b: List[float]) -> float:
        if len(vec_a) != len(vec_b):
            raise ValueError(f"Dimensões incompatíveis na busca: {len(vec_a)} e {len(vec_b)}")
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
        friendly_filter: str = None,
        min_similarity: float = DEFAULT_MIN_SIMILARITY
    ) -> List[Tuple[Dict[str, Any], float]]:
        if not 0.0 <= min_similarity <= 1.0:
            raise ValueError("min_similarity deve estar entre 0 e 1")
        if not self.vectors:
            return []

        query_vec = self.embedder.embed_text(query)
        if (
            len(query_vec) != self.embedder.output_dimension
            or any(not isinstance(value, (int, float)) or not math.isfinite(value) for value in query_vec)
        ):
            raise ValueError("Dimensão do embedding da consulta incompatível com o índice")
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

            final_score = max(0.0, min(1.0, cos_sim + min(exact_match_boost, 0.40)))
            if final_score >= min_similarity:
                scored_results.append((meta, final_score))

        scored_results.sort(key=lambda x: x[1], reverse=True)
        return scored_results[:top_k]
