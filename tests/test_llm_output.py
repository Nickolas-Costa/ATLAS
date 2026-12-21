import unittest

from rag.llm_engine import clean_llm_output


class CleanLlmOutputTest(unittest.TestCase):
    def test_laco_de_decisao_final_e_cortado(self):
        raw = ("A regra exige X (MO 1, item 2).\nDECISAO_FINAL:\nDe acordo com o normativo...\n"
               "De acordo com o negócios...\nDe acordo com o negócios...\nDe acordo com o negócios...")
        answer, decision = clean_llm_output(raw)
        self.assertEqual(answer, "A regra exige X (MO 1, item 2).")
        self.assertNotIn("negócios", decision)

    def test_decisao_em_uma_linha(self):
        answer, decision = clean_llm_output("Resposta.\n\n**DECISAO_FINAL**: De acordo com o normativo MO 1, pode.")
        self.assertEqual(answer, "Resposta.")
        self.assertEqual(decision, "De acordo com o normativo MO 1, pode.")

    def test_linhas_repetidas_na_resposta_somem(self):
        answer, _ = clean_llm_output("Item A.\nItem B.\nItem A.\nItem B.")
        self.assertEqual(answer, "Item A.\nItem B.")

    def test_sem_marcador(self):
        answer, decision = clean_llm_output("Só resposta.")
        self.assertEqual(answer, "Só resposta.")
        self.assertIn("não produziu", decision)


if __name__ == "__main__":
    unittest.main()
