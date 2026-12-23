import hashlib
import math
import unittest

import config
from core.embedder import LocalEmbedder


def dense_reference(embedder, text):
    """Cálculo antigo (vetor denso por token), para garantir que o atalho esparso não muda o índice."""
    tokens = embedder._tokenize(text)
    dim = embedder.dim
    if not tokens:
        return [0.0] * dim
    acc = [0.0] * dim
    for token in tokens:
        vec = [0.0] * dim
        h = hashlib.sha256(token.encode("utf-8")).digest()
        for i in range(min(len(h), dim)):
            vec[(h[i] + i * 7) % dim] += ((h[i] % 31) - 15) / 15.0
        for n in (3, 4):
            for j in range(len(token) - n + 1):
                sub_h = hashlib.md5(token[j:j + n].encode("utf-8")).digest()
                vec[(sub_h[0] + j * 13) % dim] += 0.5 * ((sub_h[1] % 21) - 10) / 10.0
        weight = 2.5 if token.upper() in config.ATLAS_GLOSSARY or embedder._PREFIX_RE.match(token) else 1.0
        for d in range(dim):
            acc[d] += vec[d] * weight
    norm = math.sqrt(sum(x * x for x in acc))
    return [x / norm for x in acc] if norm > 0 else acc


class EmbedderSparseTests(unittest.TestCase):
    def test_vetor_esparso_igual_ao_denso(self):
        embedder = LocalEmbedder()
        if embedder._st_model:
            self.skipTest("modelo bge-m3 instalado")
        for text in ["Financiamento HAB MN 37971 com FGTS e cotista", "", "!!!", "aa", "renda renda renda familiar"]:
            self.assertEqual(embedder.embed_text(text), dense_reference(embedder, text))
            self.assertEqual(embedder.embed_text(text), dense_reference(embedder, text))  # agora vindo do cache


if __name__ == "__main__":
    unittest.main()
