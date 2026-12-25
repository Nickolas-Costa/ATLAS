import copy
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
        # Publicação CAIXA: cotista N/NE 4,50% nesta subfaixa (normal = +0,5 p.p.).
        self.assertEqual((r["normal_bps"], r["cotista_bps"], r["applied_bps"]), (500, 450, 450))
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 600000), "nne", True)  # f3-1
        self.assertEqual((r["normal_bps"], r["applied_bps"], r["status"]), (750, 700, "confirmed"))
        # A publicação mostra as taxas de cotista, então o desconto do MCMV vem confirmado.
        self.assertEqual((r["cotista_status"], r["applied_status"]), ("confirmed", "confirmed"))
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 600000), "nne", False)
        self.assertEqual((r["status"], r["cotista_status"], r["applied_status"]), ("confirmed", "confirmed", "confirmed"))
        # Com o desconto pending, a taxa reduzida não pode sair confirmada.
        rs = copy.deepcopy(self.rs)
        next(p for p in rs["programs"] if p["id"] == "mcmv")["meta"]["status"] = "pending"
        r = engine.rate_for(rs, engine.find_bracket(rs, 600000), "nne", True)
        self.assertEqual((r["cotista_status"], r["applied_status"]), ("pending", "pending"))
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 1000000), "nne", True)  # f4-1
        self.assertEqual((r["cotista_status"], r["applied_status"]), (None, "confirmed"))
        self.assertEqual(r["effective_status"], "aguardando_regulamentacao")
    def test_faixa4_sem_desconto(self):
        r = engine.rate_for(self.rs, engine.find_bracket(self.rs, 1000000), "nne", cotista=True)
        self.assertEqual((r["normal_bps"], r["cotista_bps"], r["applied_bps"]), (900, None, 900))
    def test_regiao_nao_configurada(self):
        b = engine.find_bracket(self.rs, 380000)  # f2-2
        b["rates"]["demais"] = None
        r = engine.rate_for(self.rs, b, "demais", False)
        self.assertEqual((r["applied_bps"], r["status"]), (None, "pending"))
    def test_limite_imovel(self):
        f1 = engine.find_bracket(self.rs, 100000)
        self.assertEqual(engine.property_limit(self.rs, f1, "A1")["cents"], 29000000)
        d4 = engine.property_limit(self.rs, f1, "D4")
        self.assertEqual((d4["cents"], d4["status"]), (22500000, "confirmed"))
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

class EngineValidacaoTests(unittest.TestCase):
    def setUp(self): self.rs = engine.load_seed()
    def test_seed_valido(self): self.assertEqual([i for i in engine.validate(self.rs) if i["level"]=="error"], [])
    def test_sobreposicao(self):
        self.rs["brackets"][1]["income_min_cents"] = 200000
        self.assertTrue(any(i["level"]=="error" and "f1-2" in i["path"] for i in engine.validate(self.rs)))
    def test_lacuna_e_warning(self):
        self.rs["brackets"][1]["income_min_cents"] = 220000
        self.assertTrue(any(i["level"]=="warning" for i in engine.validate(self.rs)))
    def test_taxa_negativa_e_desconto_invalido(self):
        self.rs["brackets"][0]["rates"]["nne"]["normal_bps"] = -1
        self.rs["brackets"][9]["cotista_eligible"] = True     # f4-2
        levels = [i for i in engine.validate(self.rs) if i["level"] == "error"]
        self.assertGreaterEqual(len(levels), 2)
    def test_min_maior_que_max(self):
        self.rs["brackets"][0]["income_max_cents"] = -5
        self.assertTrue(any(i["level"]=="error" for i in engine.validate(self.rs)))
    def test_id_duplicado_e_default_cell(self):
        self.rs["brackets"][1]["id"] = "f1-1"
        self.rs["urban_matrix"]["default_cell"] = "Z9"
        paths = [i["path"] for i in engine.validate(self.rs) if i["level"] == "error"]
        self.assertTrue(any("id" in p for p in paths)); self.assertTrue(any("default_cell" in p for p in paths))
    def test_desconto_maior_que_taxa(self):
        self.rs["brackets"][0]["rates"]["nne"]["normal_bps"] = 50
        self.assertTrue(any(i["level"]=="error" for i in engine.validate(self.rs)))


class EngineClassifySnapshotTests(unittest.TestCase):
    def setUp(self): self.rs = engine.load_seed()
    def test_classify_alternativas(self):
        c = engine.classify(self.rs, 1300001, "nne", cotista=True, cell="D4")
        self.assertTrue(c["above_mcmv"]); self.assertIsNone(c["bracket"])
        self.assertEqual({a["program"] for a in c["alternatives"]}, {"pro_cotista", "sbpe"})
        c = engine.classify(self.rs, 300000, "nne", cotista=False, cell="D4")
        self.assertNotIn("pro_cotista", {a["program"] for a in c["alternatives"]})
        self.assertFalse(c["subsidy"]["guaranteed"]); self.assertTrue(c["subsidy"]["reference_eligible"])
        self.assertFalse(c["above_mcmv"]); self.assertEqual(c["bracket"]["id"], "f1-3")
    def test_snapshot_isencao_sem_municipio(self):
        s = engine.resolve_snapshot(self.rs, "nne", "D4")
        self.assertIsNone(s["tax_exemption"]["cents"])
        self.assertIn("legislação municipal", s["tax_exemption"]["message"])
        self.assertEqual(len(s["rows"]), 10)
        self.assertIsNone(s["updated_at"]); self.assertEqual(s["cell"], "D4")
        self.assertEqual(s["rows"][0]["rate"]["cotista_bps"], 400)  # 4,00%: 1ª linha da publicação
    def test_snapshot_com_municipio(self):
        s = engine.resolve_snapshot(self.rs, "nne", "D4", {"tax_exemption_limit_cents": 123400, "source": "Lei X"})
        self.assertEqual(s["tax_exemption"]["cents"], 123400); self.assertEqual(s["tax_exemption"]["source"], "Lei X")


class EngineDiffTests(unittest.TestCase):
    def setUp(self): self.rs = engine.load_seed()
    def test_mark_user_changes(self):
        new = copy.deepcopy(self.rs); new["brackets"][0]["rates"]["nne"]["normal_bps"] = 410
        out = engine.mark_user_changes(self.rs, new)
        self.assertEqual(out["brackets"][0]["meta"]["status"], "user")
        self.assertEqual(out["brackets"][1]["meta"]["status"], self.rs["brackets"][1]["meta"]["status"])
    def test_status_manual_preservado(self):
        new = copy.deepcopy(self.rs); new["brackets"][0]["rates"]["nne"]["normal_bps"] = 410
        new["brackets"][0]["meta"]["status"] = "pending"
        self.assertEqual(engine.mark_user_changes(self.rs, new)["brackets"][0]["meta"]["status"], "pending")
    def test_item_novo_marcado_user(self):
        new = copy.deepcopy(self.rs); b = copy.deepcopy(new["brackets"][0]); b["id"] = "f1-x"
        b["meta"]["status"] = "confirmed"; new["brackets"].append(b)
        self.assertEqual(engine.mark_user_changes(self.rs, new)["brackets"][-1]["meta"]["status"], "user")
    def test_item_novo_marca_meta_aninhado(self):
        new = copy.deepcopy(self.rs); b = copy.deepcopy(next(x for x in new["brackets"] if x["id"] == "f4-1"))
        b["id"] = "f4-9"; b["meta"]["status"] = "confirmed"; b["property_limit"]["meta"]["status"] = "confirmed"
        new["brackets"].append(b)
        out = engine.mark_user_changes(self.rs, new)["brackets"][-1]
        self.assertEqual((out["meta"]["status"], out["property_limit"]["meta"]["status"]), ("user", "user"))
        b["property_limit"]["meta"]["status"] = "pending"
        out = engine.mark_user_changes(self.rs, new)["brackets"][-1]
        self.assertEqual(out["property_limit"]["meta"]["status"], "pending")
    def test_celula_editada_vira_user(self):
        new = copy.deepcopy(self.rs); new["urban_matrix"]["limits_cents"]["A1"] += 100
        out = engine.mark_user_changes(self.rs, new); b = out["brackets"][0]
        self.assertEqual(engine.property_limit(out, b, "A1")["status"], "user")
        self.assertEqual(engine.property_limit(out, b, "B1")["status"], "confirmed")
    def test_snapshot_label_sem_depender_da_faixa_0(self):
        self.rs["brackets"][0]["property_limit"] = {"kind": "fixed", "cents": 1,
            "meta": {"status": "confirmed"}}
        self.assertIn("Centros Sub-Regionais", engine.resolve_snapshot(self.rs, "nne", "D4")["cell_label"])
    def test_diff(self):
        new = copy.deepcopy(self.rs); new["brackets"][0]["rates"]["nne"]["normal_bps"] = 410
        self.assertEqual(engine.diff(self.rs, new),
                         [{"path": "brackets[f1-1].rates.nne.normal_bps", "old": 450, "new": 410}])


class EngineSbpeRegimeTests(unittest.TestCase):
    def setUp(self): self.rs = engine.load_seed()
    def test_limite_inclusivo_sfh_sfi(self):
        r = engine.sbpe_regime(self.rs, 225000000)
        self.assertEqual((r["regime"], r["property_limit_cents"], r["unlimited"], r["fgts_allowed"]),
                         ("sfh", 225000000, False, True))
        r = engine.sbpe_regime(self.rs, 225000001)
        self.assertEqual((r["regime"], r["property_limit_cents"], r["unlimited"], r["fgts_allowed"]),
                         ("sfi", None, True, False))
    def test_sem_valor(self):
        r = engine.sbpe_regime(self.rs, None)
        self.assertIsNone(r["regime"]); self.assertEqual(r["property_limit_cents"], 225000000)
        self.assertIsNone(r["fgts_allowed"])
    def test_status_user(self):
        sbpe = next(p for p in self.rs["programs"] if p["id"] == "sbpe")
        for k in ("sfh", "sfi"):
            self.assertEqual(sbpe["regimes"][k]["meta"]["status"], "user")
            self.assertEqual(sbpe["regimes"][k]["meta"]["source"], "Informado pelo usuário em 19/12/2026")
        self.assertEqual(engine.sbpe_regime(self.rs, 1)["status"], "user")
    def test_conjunto_sem_regimes_nao_quebra(self):
        sbpe = next(p for p in self.rs["programs"] if p["id"] == "sbpe"); sbpe.pop("regimes")
        r = engine.sbpe_regime(self.rs, 300000000)
        self.assertEqual((r["regime"], r["property_limit_cents"], r["status"]), (None, None, "pending"))
    def test_classify_com_valor(self):
        c = engine.classify(self.rs, 2000000, "nne", False, "D4", property_value_cents=300000000)
        alt = next(a for a in c["alternatives"] if a["program"] == "sbpe")
        self.assertEqual(alt["regime"]["regime"], "sfi")
        self.assertIsNone(alt["property_limit_cents"]); self.assertTrue(alt["unlimited"])
        c = engine.classify(self.rs, 2000000, "nne", False, "D4")
        alt = next(a for a in c["alternatives"] if a["program"] == "sbpe")
        self.assertIsNone(alt["regime"]["regime"]); self.assertEqual(alt["property_limit_cents"], 225000000)
    def test_editar_regime_marca_so_o_regime(self):
        new = copy.deepcopy(self.rs)
        sbpe = next(p for p in new["programs"] if p["id"] == "sbpe")
        sbpe["regimes"]["sfh"]["meta"]["status"] = "confirmed"
        base = copy.deepcopy(new)
        sbpe["regimes"]["sfh"]["max_ltv_bps"] = 7000
        out = next(p for p in engine.mark_user_changes(base, new)["programs"] if p["id"] == "sbpe")
        self.assertEqual((out["regimes"]["sfh"]["meta"]["status"], out["meta"]["status"]), ("user", "pending"))
    def test_validate_regimes(self):
        reg = next(p for p in self.rs["programs"] if p["id"] == "sbpe")["regimes"]
        reg["sfh"]["max_ltv_bps"] = 12000
        reg["sfh"]["max_income_commitment_bps"] = -1
        reg["sfh"]["max_cet_bps"] = -1
        reg["sfh"]["max_term_months"] = 0
        reg["sfh"]["property_limit_cents"] = 0
        paths = {i["path"] for i in engine.validate(self.rs) if i["level"] == "error"}
        for k in ("max_ltv_bps", "max_income_commitment_bps", "max_cet_bps", "max_term_months", "property_limit_cents"):
            self.assertIn(f"programs[sbpe].regimes.sfh.{k}", paths)
        reg["sfh"].pop("property_limit_cents")
        self.assertTrue(any(i["path"] == "programs[sbpe].regimes.sfh.property_limit_cents"
                            for i in engine.validate(self.rs) if i["level"] == "error"))


class EngineEnquadramentoTests(unittest.TestCase):
    def setUp(self): self.rs = engine.load_seed()
    def progs(self, c): return {a["program"] for a in c["alternatives"]}
    def test_seed_status(self):
        el = self.rs["eligibility"]
        self.assertEqual(self.rs["seed_version"], 4)
        self.assertEqual(el["owns_nearby_property"]["meta"]["status"], "user")
        self.assertEqual(el["prior_subsidy"]["meta"]["status"], "pending")
        self.assertEqual(el["prior_subsidy"]["cutoff_label"], "maio/2005")
        self.assertEqual({n["when"] for n in el["notices"]}, {"mcmv", "novo", "usado"})
        self.assertTrue(all(n["meta"]["status"] == "user" for n in el["notices"]))
    def test_none_mantem_comportamento_atual(self):
        a = engine.classify(self.rs, 300000, "nne", True, "D4")
        b = engine.classify(self.rs, 300000, "nne", True, "D4", None, None, None, None)
        self.assertEqual(a, b)
        self.assertEqual(a["bracket"]["id"], "f1-3"); self.assertEqual(self.progs(a), {"pro_cotista", "sbpe"})
        self.assertTrue(a["eligibility"]["mcmv"]); self.assertEqual(a["eligibility"]["status"], "pending")
        self.assertFalse(a["subsidy"]["lost_by_prior"]); self.assertTrue(a["subsidy"]["reference_eligible"])
        self.assertTrue(a["ask_prior_subsidy"])
        self.assertEqual([n["when"] for n in a["notices"]], ["mcmv"])
    def test_r1_sim_sobra_so_sbpe(self):
        c = engine.classify(self.rs, 300000, "nne", True, "D4", owns_nearby_property=True)
        el = c["eligibility"]
        self.assertFalse(el["mcmv"]); self.assertEqual(el["excluded_by"], ["owns_nearby_property"])
        self.assertEqual(el["status"], "user"); self.assertTrue(el["reasons"])
        self.assertEqual(self.progs(c), {"sbpe"})
        self.assertEqual(c["bracket"]["id"], "f1-3")  # só referência
        self.assertFalse(c["subsidy"]["reference_eligible"]); self.assertFalse(c["ask_prior_subsidy"])
        self.assertEqual(c["notices"], [])
        # Acima do MCMV também perde o Pró-Cotista.
        self.assertEqual(self.progs(engine.classify(self.rs, 1300001, "nne", True, "D4", owns_nearby_property=True)), {"sbpe"})
    def test_r1_nao(self):
        c = engine.classify(self.rs, 300000, "nne", True, "D4", owns_nearby_property=False)
        self.assertTrue(c["eligibility"]["mcmv"]); self.assertEqual(c["eligibility"]["status"], "user")
        self.assertEqual(self.progs(c), {"pro_cotista", "sbpe"})
    def test_r2_tira_subsidio_e_mantem_faixa(self):
        base = engine.classify(self.rs, 300000, "nne", False, "D4")
        c = engine.classify(self.rs, 300000, "nne", False, "D4", prior_subsidy=True)
        self.assertTrue(c["subsidy"]["lost_by_prior"]); self.assertFalse(c["subsidy"]["reference_eligible"])
        for k in ("bracket", "rate", "property_limit"):
            self.assertEqual(c[k], base[k])
        self.assertTrue(c["eligibility"]["mcmv"])
    def test_r2_ignorado_fora_do_mcmv(self):
        c = engine.classify(self.rs, 1300001, "nne", False, "D4", prior_subsidy=True)
        self.assertFalse(c["ask_prior_subsidy"]); self.assertFalse(c["subsidy"]["lost_by_prior"])
        c = engine.classify(self.rs, 300000, "nne", False, "D4", owns_nearby_property=True, prior_subsidy=True)
        self.assertFalse(c["subsidy"]["lost_by_prior"])
    def test_quadros_filtrados_por_when(self):
        ids = lambda c: [n["when"] for n in c["notices"]]
        self.assertEqual(ids(engine.classify(self.rs, 300000, "nne", False, "D4", property_condition="novo")), ["mcmv", "novo"])
        self.assertEqual(ids(engine.classify(self.rs, 300000, "nne", False, "D4", property_condition="usado")), ["mcmv", "usado"])
        self.assertEqual(ids(engine.classify(self.rs, 1300001, "nne", False, "D4", property_condition="novo")), ["novo"])
        n = engine.classify(self.rs, 1300001, "nne", False, "D4", property_condition="usado")["notices"][0]
        self.assertEqual(set(n), {"id", "title", "body", "when", "status"})
    def test_payload_v2_sem_eligibility(self):
        self.rs.pop("eligibility")
        self.assertEqual([i for i in engine.validate(self.rs) if i["level"] == "error"], [])
        c = engine.classify(self.rs, 300000, "nne", True, "D4", True, "novo", True)
        self.assertTrue(c["eligibility"]["mcmv"]); self.assertIsNone(c["eligibility"]["status"])
        self.assertEqual(self.progs(c), {"pro_cotista", "sbpe"})
        self.assertFalse(c["ask_prior_subsidy"]); self.assertFalse(c["subsidy"]["lost_by_prior"])
        self.assertEqual(c["notices"], [])
        self.assertIsNone(engine.resolve_snapshot(self.rs, "nne", "D4")["eligibility"])
    def test_validate_eligibility(self):
        el = self.rs["eligibility"]
        el["owns_nearby_property"]["excludes"] = ["mcmv", "xyz"]
        el["prior_subsidy"]["effect"] = "tudo"
        el["notices"][0]["when"] = "sempre"
        el["notices"][1]["id"] = el["notices"][0]["id"]
        el["notices"][2]["title"] = " "
        paths = {i["path"] for i in engine.validate(self.rs) if i["level"] == "error"}
        nid = el["notices"][0]["id"]
        for p in ("eligibility.owns_nearby_property.excludes", "eligibility.prior_subsidy.effect",
                  f"eligibility.notices[{nid}].when", f"eligibility.notices[{nid}].id",
                  f"eligibility.notices[{el['notices'][2]['id']}].title"):
            self.assertIn(p, paths)
    def test_editar_quadro_marca_user(self):
        new = copy.deepcopy(self.rs)
        new["eligibility"]["notices"][0]["meta"]["status"] = "confirmed"
        base = copy.deepcopy(new)
        new["eligibility"]["notices"][0]["title"] = "Outro título"
        out = engine.mark_user_changes(base, new)
        self.assertEqual(out["eligibility"]["notices"][0]["meta"]["status"], "user")
        self.assertEqual(out["eligibility"]["prior_subsidy"]["meta"]["status"], "pending")


if __name__ == "__main__":
    unittest.main()
