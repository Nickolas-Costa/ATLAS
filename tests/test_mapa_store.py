import copy
import json
import tempfile
import unittest
from pathlib import Path

from mapa import engine
from mapa.store import MapaStore, MapaValidationError


def _bracket(rs, bid):
    return next(b for b in rs["brackets"] if b["id"] == bid)


class MapaStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.store = MapaStore(self.tmp / "t.sqlite")

    def test_primeiro_acesso_cria_v1(self):
        self.assertEqual(self.store.active()["version"], 1)
        self.assertEqual(len(self.store.history()), 1)

    def test_save_versiona_e_marca_user(self):
        payload = copy.deepcopy(self.store.active()["payload"])
        _bracket(payload, "f1-1")["rates"]["nne"]["normal_bps"] = 399
        r = self.store.save(payload, "ajuste")
        self.assertEqual(r["version"], 2)
        self.assertEqual(_bracket(r["payload"], "f1-1")["meta"]["status"], "user")
        v1 = self.store.get_version(1)["payload"]
        self.assertEqual(_bracket(v1, "f1-1")["rates"]["nne"]["normal_bps"], 450)
        self.assertEqual(self.store.active()["version"], 2)
        with self.assertRaises(KeyError):
            self.store.get_version(99)

    def test_save_invalido_422(self):
        payload = copy.deepcopy(self.store.active()["payload"])
        _bracket(payload, "f1-2")["income_min_cents"] = 0
        with self.assertRaises(MapaValidationError) as cm:
            self.store.save(payload, "ruim")
        self.assertTrue(cm.exception.issues)
        self.assertEqual(self.store.active()["version"], 1)

    def test_restore_preserva_historico_e_municipios(self):
        self.store.upsert_municipality({"name": "Recife", "uf": "pe", "region": "nne",
                                        "hierarchy": "A", "population_band": "1",
                                        "tax_exemption_limit_cents": None, "source": "x"})
        payload = copy.deepcopy(self.store.active()["payload"])
        payload["label"] = "Outro"
        self.store.save(payload, "v2")
        self.assertEqual(self.store.restore_default()["version"], 3)
        self.assertEqual(len(self.store.history()), 3)
        self.assertEqual(len(self.store.list_municipalities()), 1)
        self.assertEqual(self.store.list_municipalities()[0]["uf"], "PE")

    def test_restore_version(self):
        payload = copy.deepcopy(self.store.active()["payload"])
        payload["label"] = "Outro"
        self.store.save(payload, "v2")
        r = self.store.restore_version(1)
        self.assertEqual(r["version"], 3)
        self.assertEqual(r["payload"], self.store.get_version(1)["payload"])
        self.assertEqual([h["is_active"] for h in self.store.history()], [True, False, False])

    def test_seed_update(self):
        self.assertIsNone(self.store.seed_update())
        seed = engine.load_seed()
        seed["seed_version"] += 1
        seed["label"] = "Novo"
        p = self.tmp / "seed.json"
        p.write_text(json.dumps(seed, ensure_ascii=False), encoding="utf-8")
        store = MapaStore(self.tmp / "t2.sqlite", seed_path=p)
        self.assertIsNone(store.seed_update())  # v1 semeada do próprio seed v2
        store2 = MapaStore(self.tmp / "t.sqlite", seed_path=p)
        up = store2.seed_update()
        self.assertEqual(up["seed_version"], seed["seed_version"])
        self.assertTrue(any(d["path"] == "label" for d in up["diff"]))

    def test_dados_v2_sem_eligibility_continuam_e_avisam(self):
        v2 = engine.load_seed(); v2.pop("eligibility"); v2["seed_version"] = 2
        p = self.tmp / "v2.json"
        p.write_text(json.dumps(v2, ensure_ascii=False), encoding="utf-8")
        MapaStore(self.tmp / "v2.sqlite", seed_path=p).active()  # banco semeado com a v2
        store = MapaStore(self.tmp / "v2.sqlite")  # app atualizado: seed v3
        rs = store.active()["payload"]
        self.assertNotIn("eligibility", rs)
        engine.classify(rs, 300000, "nne", True, "D4", True, "usado", True)
        up = store.seed_update()
        self.assertEqual(up["seed_version"], engine.load_seed()["seed_version"])
        self.assertTrue(any(d["path"] == "eligibility" for d in up["diff"]))
        saved = store.save(copy.deepcopy(rs), "ainda v2")  # salvar sem o bloco continua válido
        self.assertNotIn("eligibility", saved["payload"])

    def test_municipio_validacao(self):
        base = {"name": "Recife", "uf": "PE", "region": "nne", "hierarchy": "A",
                "population_band": "1", "tax_exemption_limit_cents": 5}
        for bad in ({"hierarchy": "E"}, {"population_band": "5"},
                    {"tax_exemption_limit_cents": -1}, {"region": "x"}, {"uf": "PEE"}):
            with self.assertRaises(ValueError):
                self.store.upsert_municipality({**base, **bad})
        m = self.store.upsert_municipality({**base, "tax_exemption_limit_cents": None})
        self.assertIsNone(m["tax_exemption_limit_cents"])
        m = self.store.upsert_municipality({**m, "name": "Olinda"})
        self.assertEqual(self.store.list_municipalities()[0]["name"], "Olinda")
        with self.assertRaises(KeyError):
            self.store.upsert_municipality({**base, "id": 999})
        self.assertTrue(self.store.delete_municipality(m["id"]))
        self.assertFalse(self.store.delete_municipality(m["id"]))

    def test_material_crud(self):
        m = self.store.save_material({"template": "t1", "name": "Guia", "options": {"a": [1, 2]}})
        self.assertEqual(self.store.list_materials()[0]["options"], {"a": [1, 2]})
        self.store.save_material({**m, "name": "Guia 2"})
        self.assertEqual(self.store.list_materials()[0]["name"], "Guia 2")
        self.assertTrue(self.store.delete_material(m["id"]))
        self.assertEqual(self.store.list_materials(), [])


if __name__ == "__main__":
    unittest.main()
