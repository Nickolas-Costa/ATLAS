import unittest

from mapa import engine


class EngineBracketTests(unittest.TestCase):
    def setUp(self): self.rs = engine.load_seed()
    def test_ordem_seed(self):
        self.assertEqual([b["id"] for b in self.rs["brackets"]],
                         ["f1-1", "f1-2", "f1-3", "f2-1", "f2-2", "f2-3", "f3-1", "f3-2", "f4-1", "f4-2"])
    def test_fronteiras(self):
        cases = {0: "f1-1", 216000: "f1-1", 216001: "f1-2", 320000: "f1-3", 320001: "f2-1",
                 500001: "f3-1", 960000: "f3-2", 960001: "f4-1", 1160001: "f4-2", 1300000: "f4-2"}
        for cents, bid in cases.items():
            self.assertEqual(engine.find_bracket(self.rs, cents)["id"], bid, cents)
    def test_acima_do_teto_e_negativo(self):
        self.assertIsNone(engine.find_bracket(self.rs, 1300001))
        self.assertIsNone(engine.find_bracket(self.rs, -1))
    def test_desconto_cotista(self):
        b = engine.find_bracket(self.rs, 300000)              # f1-3
        r = engine.rate_for(self.rs, b, "nne", cotista=True)
        self.assertEqual((r["normal_bps"], r["cotista_bps"], r["applied_bps"]), (450, 400, 400))
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 600000), "nne", True)  # f3-1
        self.assertEqual((r["normal_bps"], r["applied_bps"], r["status"]), (750, 700, "confirmed"))
        self.assertEqual(r["effective_status"], "aguardando_regulamentacao")
    def test_faixa4_sem_desconto(self):
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 1000000), "nne", cotista=True)
        self.assertEqual((r["normal_bps"], r["cotista_bps"], r["applied_bps"]), (900, None, 900))
    def test_regiao_nao_configurada(self):
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 380000), "demais", False)  # f2-2
        self.assertEqual((r["applied_bps"], r["status"]), (None, "pending"))
    def test_limite_imovel(self):
        f1 = engine.find_bracket(self.rs, 100000)
        self.assertEqual(engine.property_limit(self.rs, f1, "A1")["cents"], 29000000)
        d4 = engine.property_limit(self.rs, f1, "D4")
        self.assertEqual((d4["cents"], d4["status"]), (22500000, "pending"))
        self.assertEqual(d4["label"], "D4 · Centros Sub-Regionais · Abaixo de 100 mil hab.")
        self.assertIsNone(engine.property_limit(self.rs, f1, "D1")["cents"])
        f3 = engine.find_bracket(self.rs, 600000)
        self.assertEqual(engine.property_limit(self.rs, f3, "A1")["cents"], 40000000)
    def test_limite_fixo_pendente(self):
        f3 = engine.find_bracket(self.rs, 600000)  # taxa confirmada, limite pendente
        self.assertEqual(engine.rate_for(self.rs, f3, "nne", False)["status"], "confirmed")
        self.assertEqual(engine.property_limit(self.rs, f3, "A1")["status"], "pending")
    def test_celula_invalida(self):
        with self.assertRaises(ValueError):
            engine.property_limit(self.rs, engine.find_bracket(self.rs, 1), "Z9")


if __name__ == "__main__":
    unittest.main()
