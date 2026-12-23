"""
Motor de Embeddings Local e 100% Offline
Suporta Fallback autônomo (zero dependências externas) e integração plug-and-play com ONNX / SentenceTransformers.
"""

import math
import re
import hashlib
from typing import List
import config
from core.jobguard import checkpoint

class LocalEmbedder:
    _PREFIX_RE = re.compile(r'^(mn|co|or|rh|hab|\d+)', re.IGNORECASE)
    _TOKEN_RE = re.compile(r'\b\w+\b')

    def __init__(self, dim: int = config.EMBEDDING_DIM):
        self.dim = dim
        self._onnx_session = None
        self._st_model = None
        self._token_cache: Dict[str, List[float]] = {}
        self._init_models()

    def _init_models(self):
        """Tenta inicializar modelos de ponta locais caso estejam instalados."""
        try:
            # Se fastembed ou sentence_transformers estiverem disponíveis
            import sentence_transformers
            # Se houver modelo baixado localmente
            model_path = config.MODELS_DIR / "bge-m3"
            if model_path.exists():
                self._st_model = sentence_transformers.SentenceTransformer(str(model_path))
        except Exception:
            pass

    @property
    def model_id(self) -> str:
        if self._st_model:
            return "sentence-transformers:bge-m3"
        return "atlas-hash-subword-v1"

    @property
    def output_dimension(self) -> int:
        if self._st_model:
            dimension = self._st_model.get_sentence_embedding_dimension()
            if dimension:
                return int(dimension)
        return self.dim

    def _tokenize(self, text: str) -> List[str]:
        return self._TOKEN_RE.findall(text.lower())

    def _hash_token_to_vector(self, token: str) -> List[tuple]:
        """Vetor pseudo-semântico determinístico do token, como pares (posição, valor) não nulos, com cache."""
        cached = self._token_cache.get(token)
        if cached is not None:
            return cached

        vec = [0.0] * self.dim
        # Usa SHA-256 para espalhamento homogêneo no espaço n-dimensional
        h = hashlib.sha256(token.encode('utf-8')).digest()
        for i in range(min(len(h), self.dim)):
            idx = (h[i] + i * 7) % self.dim
            val = ((h[i] % 31) - 15) / 15.0
            vec[idx] += val
        
        # Incorpora n-grams de caracteres para aproximar sinônimos e prefixos como 'HAB', 'MN', 'cred'
        for n in (3, 4):
            for j in range(len(token) - n + 1):
                sub = token[j:j+n]
                sub_h = hashlib.md5(sub.encode('utf-8')).digest()
                idx = (sub_h[0] + j * 13) % self.dim
                vec[idx] += 0.5 * ((sub_h[1] % 21) - 10) / 10.0

        # Guarda só as posições não nulas (~45 de 384): somar zeros era a maior parte do custo.
        sparse = [(d, v) for d, v in enumerate(vec) if v != 0.0]
        if len(self._token_cache) < 50000:
            self._token_cache[token] = sparse
        return sparse

    def embed_text(self, text: str) -> List[float]:
        """Gera o vetor de embedding normalizado para um texto."""
        if self._st_model:
            try:
                emb = self._st_model.encode(text, normalize_embeddings=True)
                result = emb.tolist()
                if len(result) != self.output_dimension:
                    raise ValueError("dimensão inesperada retornada pelo modelo")
                return result
            except Exception as exc:
                raise RuntimeError(f"Falha ao gerar embedding com {self.model_id}: {exc}") from exc

        # Motor de Embedding Local Autônomo (Deterministic Semantic Subword Vector)
        tokens = self._tokenize(text)
        if not tokens:
            return [0.0] * self.dim

        accumulated = [0.0] * self.dim
        glossary = config.ATLAS_GLOSSARY
        prefix_re = self._PREFIX_RE

        for token in tokens:
            weight = 1.0
            token_upper = token.upper()
            if token_upper in glossary or prefix_re.match(token):
                weight = 2.5

            for d, v in self._hash_token_to_vector(token):
                accumulated[d] += v * weight

        # Normalização L2 (Norma Euclidiana unitária para busca por Cosseno)
        norm = math.sqrt(sum(x * x for x in accumulated))
        if norm > 0:
            return [x / norm for x in accumulated]
        return accumulated

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        if self._st_model and texts:
            # Em lote o modelo usa todos os núcleos; um texto por vez desperdiçava a CPU.
            vectors = []
            for start in range(0, len(texts), 64):
                checkpoint()
                try:
                    part = self._st_model.encode(texts[start:start + 64], normalize_embeddings=True, batch_size=32)
                except Exception as exc:
                    raise RuntimeError(f"Falha ao gerar embedding com {self.model_id}: {exc}") from exc
                vectors.extend(row.tolist() for row in part)
            return vectors
        vectors = []
        for text in texts:
            checkpoint()
            vectors.append(self.embed_text(text))
        return vectors
