"""Testes da API local /api/mapa/* (handler falso, sem rede)."""

import json
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from server import AtlasRequestHandler

TOKEN = "t"


class MapaApiTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.brand = self.tmp / "brand"
        p = mock.patch.object(config, "BRAND_DIR", self.brand)
        p.start()
        self.addCleanup(p.stop)
        db = SimpleNamespace(db_path=self.tmp / "atlas.sqlite")
        self.server = SimpleNamespace(
            api_token=TOKEN, server_port=1, assistant=SimpleNamespace(db=db), update_manager=None)

    def call(self, method, path, body=None, token=TOKEN):
        h = AtlasRequestHandler.__new__(AtlasRequestHandler)
        h.server = self.server
        raw = json.dumps(body or {}).encode()
        h.headers = {"Host": "127.0.0.1:1", "X-Atlas-Token": token, "Content-Length": str(len(raw))}
        h.path = path
        h.rfile = BytesIO(raw)
        sent = {}
        out = []
        h._headers = lambda status=200, content_type="application/json": sent.update(status=status, ctype=content_type)
        h.wfile = SimpleNamespace(write=out.append)
        getattr(h, "do_" + method)()
        data = b"".join(out)
        return sent["status"], sent["ctype"], data

    def get(self, path):
        s, c, d = self.call("GET", path)
        return s, (json.loads(d) if c == "application/json" else d)

    def post(self, path, body):
        s, _, d = self.call("POST", path, body)
        return s, json.loads(d)

    def test_snapshot_padrao(self):
        s, d = self.get("/api/mapa/snapshot?region=nne&cell=D4")
        self.assertEqual(s, 200)
        self.assertEqual(len(d["rows"]), 10)
        self.assertTrue(d["updated_at"])

    def test_snapshot_celula_invalida(self):
        self.assertEqual(self.get("/api/mapa/snapshot?cell=Z9")[0], 400)

    def test_classify_renda_invalida(self):
        for v in ("abc", -1, True):
            s, _ = self.post("/api/mapa/classify", {"income_cents": v, "region": "nne", "cotista": False, "cell": "D4"})
            self.assertEqual(s, 400, v)

    def test_classify_ok(self):
        s, d = self.post("/api/mapa/classify", {"income_cents": 300000, "region": "nne", "cotista": False, "cell": "D4"})
        self.assertEqual(s, 200)
        self.assertIn("bracket", d)

    def test_classify_valor_do_imovel(self):
        base = {"income_cents": 2000000, "region": "nne", "cotista": False, "cell": "D4"}
        for v in ("x", -1, True, 1.5):
            self.assertEqual(self.post("/api/mapa/classify", {**base, "property_value_cents": v})[0], 400, v)
        s, d = self.post("/api/mapa/classify", {**base, "property_value_cents": 225000000})
        self.assertEqual(s, 200)
        alt = next(a for a in d["alternatives"] if a["program"] == "sbpe")
        self.assertEqual(alt["regime"]["regime"], "sfh")
        s, d = self.post("/api/mapa/classify", {**base, "property_value_cents": None})
        self.assertIsNone(next(a for a in d["alternatives"] if a["program"] == "sbpe")["regime"]["regime"])

    def test_save_invalido_retorna_422_com_issues(self):
        rs = self.get("/api/mapa/ruleset")[1]["payload"]
        rs["urban_matrix"]["limits_cents"]["A1"] = -1
        s, d = self.post("/api/mapa/ruleset/save", {"payload": rs, "note": "x"})
        self.assertEqual(s, 422)
        self.assertTrue(d["issues"])

    def _save(self, mutate):
        rs = self.get("/api/mapa/ruleset")[1]["payload"]
        mutate(rs)
        return self.post("/api/mapa/ruleset/save", {"payload": rs, "note": "x"})

    def test_save_estrutura_quebrada_422_e_versao_ativa_intacta(self):
        antes = self.get("/api/mapa/ruleset")[1]["version"]
        casos = {
            "brackets vazio": lambda rs: rs.update(brackets=[]),
            "faixa sem meta": lambda rs: rs["brackets"][0].pop("meta"),
            "faixa sem rates": lambda rs: rs["brackets"][0].pop("rates"),
            "sem urban_matrix": lambda rs: rs.pop("urban_matrix"),
            "faixa sem property_limit": lambda rs: rs["brackets"][0].pop("property_limit"),
        }
        for nome, mutate in casos.items():
            s, d = self._save(mutate)
            self.assertEqual(s, 422, nome)
            self.assertTrue(d["issues"], nome)
        self.assertEqual(self.get("/api/mapa/ruleset")[1]["version"], antes)
        self.assertEqual(self.get("/api/mapa/snapshot")[0], 200)

    def test_validate_estrutura_quebrada_422(self):
        rs = self.get("/api/mapa/ruleset")[1]["payload"]
        rs.pop("urban_matrix")
        self.assertEqual(self.post("/api/mapa/ruleset/validate", {"payload": rs})[0], 422)

    def test_versao_inexistente_404(self):
        self.assertEqual(self.get("/api/mapa/ruleset?version=999")[0], 404)
        self.assertEqual(self.post("/api/mapa/ruleset/restore-version", {"version": 999})[0], 404)

    def test_diff_entre_versoes(self):
        self._save(lambda rs: rs["brackets"][0]["rates"]["nne"].update(normal_bps=410))
        s, d = self.get("/api/mapa/diff?from=1&to=2")
        self.assertEqual(s, 200)
        taxa = [x for x in d["diff"] if x["path"] == "brackets[f1-1].rates.nne.normal_bps"]
        self.assertEqual(taxa, [{"path": "brackets[f1-1].rates.nne.normal_bps", "old": 400, "new": 410}])
        self.assertEqual(self.get("/api/mapa/diff?from=1&to=1")[1], {"diff": []})
        self.assertEqual(self.get("/api/mapa/diff?from=1&to=999")[0], 404)
        self.assertEqual(self.get("/api/mapa/diff?from=1")[0], 400)

    def test_classify_enquadramento(self):
        base = {"income_cents": 300000, "region": "nne", "cotista": True, "cell": "D4"}
        for k, v in (("owns_nearby_property", "sim"), ("owns_nearby_property", 1), ("prior_subsidy", "x"),
                     ("property_condition", "seminovo"), ("property_condition", True)):
            self.assertEqual(self.post("/api/mapa/classify", {**base, k: v})[0], 400, (k, v))
        s, d = self.post("/api/mapa/classify", {**base, "owns_nearby_property": True, "property_condition": "novo"})
        self.assertEqual(s, 200)
        self.assertFalse(d["eligibility"]["mcmv"])
        self.assertEqual({a["program"] for a in d["alternatives"]}, {"sbpe"})
        self.assertEqual([n["when"] for n in d["notices"]], ["novo"])
        s, d = self.post("/api/mapa/classify", {**base, "owns_nearby_property": None, "prior_subsidy": True,
                                                "property_condition": None})
        self.assertEqual(s, 200)
        self.assertTrue(d["subsidy"]["lost_by_prior"]); self.assertTrue(d["ask_prior_subsidy"])
        self.assertIn("eligibility", self.get("/api/mapa/snapshot")[1])

    def test_save_enquadramento_invalido_422(self):
        s, d = self._save(lambda rs: rs["eligibility"]["notices"][0].update(when="sempre"))
        self.assertEqual(s, 422)
        s, d = self._save(lambda rs: rs["eligibility"]["notices"][0].update(title="Novo título"))
        self.assertEqual(s, 200)
        self.assertEqual(d["payload"]["eligibility"]["notices"][0]["meta"]["status"], "user")

    def test_brand_traversal(self):
        for name in ("..%2Fatlas.sqlite", "x.exe", "../atlas.sqlite"):
            self.assertEqual(self.call("GET", f"/api/mapa/brand?name={name}")[0], 400, name)
        self.assertEqual(self.call("GET", "/api/mapa/brand?name=caixa-logo.svg")[0], 404)
        self.brand.mkdir()
        (self.brand / "caixa-logo.svg").write_bytes(b"<svg/>")
        s, ctype, data = self.call("GET", "/api/mapa/brand?name=caixa-logo.svg")
        self.assertEqual((s, ctype, data), (200, "image/svg+xml", b"<svg/>"))

    def test_brand_status_vazio_e_com_arquivos(self):
        self.assertEqual(self.get("/api/mapa/brand-status")[1],
                         {"caixa_logo": None, "partner_logo": None, "fonts": []})
        self.brand.mkdir()
        (self.brand / "parceiro-logo.png").write_bytes(b"x")
        (self.brand / "fonte-a.woff2").write_bytes(b"x")
        (self.brand / "lixo.exe").write_bytes(b"x")
        self.assertEqual(self.get("/api/mapa/brand-status")[1],
                         {"caixa_logo": None, "partner_logo": "parceiro-logo.png", "fonts": ["fonte-a.woff2"]})

    def test_open_folder_mockado(self):
        with mock.patch("os.startfile", create=True) as sf:
            s, _ = self.post("/api/mapa/brand/open-folder", {})
        self.assertEqual(s, 200)
        sf.assert_called_once_with(str(self.brand))

    def test_municipios_crud(self):
        m = {"name": "Teste", "uf": "SP", "region": "demais", "hierarchy": "D", "population_band": "4"}
        s, d = self.post("/api/mapa/municipalities/save", m)
        self.assertEqual(s, 200)
        self.assertEqual(len(self.get("/api/mapa/municipalities")[1]["municipalities"]), 1)
        s, d2 = self.get(f"/api/mapa/snapshot?municipality_id={d['id']}")
        self.assertEqual((s, d2["region"], d2["cell"]), (200, "demais", "D4"))
        self.assertEqual(self.post("/api/mapa/municipalities/save", {**m, "id": 999})[0], 404)
        self.assertEqual(self.post("/api/mapa/municipalities/delete", {"id": d["id"]})[0], 200)
        self.assertEqual(self.post("/api/mapa/municipalities/delete", {"id": d["id"]})[0], 404)


if __name__ == "__main__":
    unittest.main()
