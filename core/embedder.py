"""
Motor de Embeddings Local e 100% Offline
Suporta Fallback autônomo (zero dependências externas) e integração plug-and-play com ONNX / SentenceTransformers.
"""

import math
import re
import hashlib
from typing import List
import config

class LocalEmbedder:
    def __init__(self, dim: int = config.EMBEDDING_DIM):
        self.dim = dim
        self._onnx_session = None
        self._st_model = None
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
        text = text.lower()
        # Normalização simples de caracteres e palavras
        tokens = re.findall(r'\b\w+\b', text)
        return tokens

    def _hash_token_to_vector(self, token: str) -> List[float]:
        """Gera um vetor pseudo-semântico determinístico para subwords e tokens bancários."""
        vec = [0.0] * self.dim
        # Usa SHA-256 para espalhamento homogêneo no espaço n-dimensional
        h = hashlib.sha256(token.encode('utf-8')).digest()
        for i in range(min(len(h), self.dim)):
            idx = (h[i] + i * 7) % self.dim
            val = ((h[i] % 31) - 15) / 15.0
            vec[idx] += val
        
        # Incorpora n-grams de caracteres para aproximar sinônimos e prefixos como 'HAB', 'MN', 'cred'
        for n in [3, 4]:
            for j in range(len(token) - n + 1):
                sub = token[j:j+n]
                sub_h = hashlib.md5(sub.encode('utf-8')).digest()
                idx = (sub_h[0] + j * 13) % self.dim
                vec[idx] += 0.5 * ((sub_h[1] % 21) - 10) / 10.0

        return vec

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
        for token in tokens:
            # Peso especial para siglas e códigos do glossário operacional
            weight = 1.0
            token_upper = token.upper()
            if token_upper in config.ATLAS_GLOSSARY or re.match(r'^(mn|co|or|rh|hab|\d+)', token.lower()):
                weight = 2.5

            token_vec = self._hash_token_to_vector(token)
            for d in range(self.dim):
                accumulated[d] += token_vec[d] * weight

        # Normalização L2 (Norma Euclidiana unitária para busca por Cosseno)
        norm = math.sqrt(sum(x * x for x in accumulated))
        if norm > 0:
            return [x / norm for x in accumulated]
        return accumulated

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_text(t) for t in texts]
