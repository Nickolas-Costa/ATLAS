import tempfile
import unittest
from pathlib import Path

from mapa.checklists import ChecklistLinks, extract_items, join_chunks

# Checklist sintético no mesmo formato de tabela dos checklists reais (sem conteúdo real).
SAMPLE = (
    "Grau de sigilo\n#TESTE\n"
    "Proponente | Ok\n"
    "Documento de identificação | (\u2002) Sim\n"
    "Pacto antenupcial, quando houver | (\u2002) Sim, se aplicável\n(\u2002) Não se aplica\n"
    "Garantia | Ok\n"
    "Matrícula atualizada | ( ) Sim\n"
    "Matrícula atualizada | ( ) Sim\n"
    "Texto solto sem tabela\n"
)


class ChecklistExtractTest(unittest.TestCase):
    def test_grupos_e_itens(self):
        groups = extract_items(SAMPLE)
        self.assertEqual([g["title"] for g in groups], ["Proponente", "Garantia"])
        self.assertEqual(groups[0]["items"], [
            {"text": "Documento de identificação", "conditional": False},
            {"text": "Pacto antenupcial, quando houver", "conditional": True},
        ])
        self.assertEqual(len(groups[1]["items"]), 1)  # repetido some

    def test_trechos_sobrepostos_viram_texto_unico(self):
        full = SAMPLE * 1
        a, b = full[:120], full[80:]  # 40 caracteres repetidos, como o CHUNK_OVERLAP
        text = join_chunks([{"page_number": 1, "content": a}, {"page_number": 1, "content": b}])
        self.assertEqual(text, full)

    def test_documento_sem_checklist(self):
        self.assertEqual(extract_items("1.1 Regra geral do programa.\nTabela | 275.000 | 270.000"), [])

    def test_matriz_por_programa(self):
        matriz = (
            "PROPONENTE | CCFGTS/ | PMCMV | CCSBPE | RECURSOS\nLIVRES | PRÓ-COTISTA\n"
            "1 | Ficha cadastral | X | X | X | X\n"
            "2 | Extrato do FGTS\n"
            "dos últimos meses | X | - | - | X\n"
            "IMÓVEL NOVO | CCFGTS/PMCMV | CCSBPE | RECURSOS LIVRES | PRÓ-COTISTA\n"
            "3 | Habite-se | X | - | - | -\n"
        )
        mcmv = extract_items(matriz, "mcmv")
        self.assertEqual([g["title"] for g in mcmv], ["PROPONENTE", "IMÓVEL NOVO"])
        self.assertEqual([i["text"] for i in mcmv[0]["items"]], ["Ficha cadastral", "Extrato do FGTS dos últimos meses"])
        sbpe = extract_items(matriz, "sbpe")
        self.assertEqual([i["text"] for g in sbpe for i in g["items"]], ["Ficha cadastral"])
        self.assertEqual(extract_items(matriz, "egi"), [])  # sem coluna de EGI e sem "( ) Sim"

    def test_vinculos(self):
        with tempfile.TemporaryDirectory() as tmp:
            links = ChecklistLinks(Path(tmp) / "a.sqlite")
            links.set("mcmv", "Checklist MCMV")
            links.set("mcmv", "Checklist MCMV v2")
            self.assertEqual(links.all(), {"mcmv": "Checklist MCMV v2"})
            links.set("mcmv", None)
            self.assertEqual(links.all(), {})
            with self.assertRaises(ValueError):
                links.set("inexistente", "x")


if __name__ == "__main__":
    unittest.main()
