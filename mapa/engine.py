"""Motor puro de enquadramento do Mapa: faixa, taxa e limite do imóvel."""
import copy
import json
from pathlib import Path

import config

SEED_PATH = config.SEED_DIR / "mapa" / "habitacional.json"
_FORCA = {"confirmed": 2, "user": 1, "pending": 0}


def load_seed(path: Path = SEED_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _mais_fraco(*status: str) -> str:
    return min(status, key=lambda s: _FORCA.get(s, 0))


def find_bracket(rs: dict, income_cents: int) -> dict | None:
    for b in rs["brackets"]:
        if b["income_min_cents"] <= income_cents <= b["income_max_cents"]:
            return b
    return None


def rate_for(rs: dict, bracket: dict, region: str, cotista: bool) -> dict:
    meta = bracket["meta"]
    rate = bracket["rates"].get(region)
    normal = rate["normal_bps"] if rate else None
    prog = next(p for p in rs["programs"] if p["id"] == bracket["program"])
    cot = normal - prog["cotista_discount_bps"] if normal is not None and bracket["cotista_eligible"] else None
    status = _mais_fraco(meta["status"], rate.get("status", "confirmed") if rate else "pending")
    # A taxa cotista depende também do desconto do programa, que tem status próprio.
    cot_status = _mais_fraco(status, prog["meta"]["status"]) if cot is not None else None
    applied_cot = cotista and cot is not None
    return {"normal_bps": normal, "cotista_bps": cot,
            "applied_bps": cot if applied_cot else normal,
            "status": status, "cotista_status": cot_status,
            "applied_status": cot_status if applied_cot else status,
            "effective_status": meta["effective_status"]}


def cell_label(rs: dict, cell: str) -> str:
    m = rs["urban_matrix"]
    h = next(x["name"] for x in m["hierarchies"] if x["id"] == cell[0])
    p = next(x["name"] for x in m["population_bands"] if x["id"] == cell[1:])
    return f"{cell} · {h} · {p}"


def property_limit(rs: dict, bracket: dict, cell: str) -> dict:
    pl = bracket["property_limit"]
    if pl["kind"] == "fixed":
        return {"cents": pl["cents"], "cell": None, "label": "Limite fixo da faixa",
                "status": pl["meta"]["status"]}
    m = rs["urban_matrix"]
    if cell not in m["limits_cents"]:
        raise ValueError(f"Célula inválida: {cell}")
    return {"cents": m["limits_cents"][cell], "cell": cell, "label": cell_label(rs, cell),
            "status": m["cell_status"][cell] if m["limits_cents"][cell] is not None else "pending"}


def _item(level: str, path: str, message: str) -> dict:
    return {"level": level, "path": path, "message": message}


def validate(rs: dict) -> list[dict]:
    out = []
    ids = set()
    if not rs["brackets"]:
        out.append(_item("error", "brackets", "Nenhuma faixa de renda definida"))
    for b in rs["brackets"]:
        bid = b["id"]
        p = f"brackets[{bid}]"
        if bid in ids:
            out.append(_item("error", f"{p}.id", f"Id duplicado: {bid}"))
        ids.add(bid)
        if b["income_min_cents"] < 0 or b["income_max_cents"] < 0:
            out.append(_item("error", f"{p}.income", "Renda negativa"))
        if b["income_min_cents"] > b["income_max_cents"]:
            out.append(_item("error", f"{p}.income", "Renda mínima maior que a máxima"))
        if b["cotista_eligible"] and b["group"] == "Faixa 4":
            out.append(_item("error", f"{p}.cotista_eligible", "Faixa 4 não tem desconto cotista"))
        prog = next((x for x in rs["programs"] if x["id"] == b["program"]), None)
        if prog is None:
            out.append(_item("error", f"{p}.program", f"Programa inexistente: {b['program']}"))
        for reg, r in b["rates"].items():
            n = r["normal_bps"] if r else None
            if n is None:
                continue
            if n < 0:
                out.append(_item("error", f"{p}.rates.{reg}.normal_bps", "Taxa negativa"))
            elif b["cotista_eligible"] and prog and prog.get("cotista_discount_bps", 0) >= n:
                out.append(_item("error", f"{p}.rates.{reg}.normal_bps", "Desconto cotista maior ou igual à taxa"))
        pl = b["property_limit"]
        if pl["kind"] == "fixed" and (pl["cents"] is None or pl["cents"] < 0):
            out.append(_item("error", f"{p}.property_limit.cents", "Limite do imóvel inválido"))
    m = rs["urban_matrix"]
    if m["default_cell"] not in m["limits_cents"]:
        out.append(_item("error", "urban_matrix.default_cell", f"Célula padrão inexistente: {m['default_cell']}"))
    for c, v in m["limits_cents"].items():
        if v is not None and v < 0:
            out.append(_item("error", f"urban_matrix.limits_cents.{c}", "Limite negativo"))
    for prog in rs["programs"]:
        for k in ("rate_bps", "property_limit_cents"):
            if (prog.get(k) or 0) < 0:
                out.append(_item("error", f"programs[{prog['id']}].{k}", "Valor negativo"))
    for prog in rs["programs"]:
        if "regimes" not in prog:
            continue
        p = f"programs[{prog['id']}].regimes.sfh"
        sfh = (prog["regimes"] or {}).get("sfh") or {}
        if (sfh.get("property_limit_cents") or 0) <= 0:
            out.append(_item("error", f"{p}.property_limit_cents", "Teto do SFH obrigatório e maior que zero"))
        for k, teto in (("max_cet_bps", None), ("max_ltv_bps", 10000), ("max_income_commitment_bps", 10000)):
            v = sfh.get(k)
            if v is not None and (v < 0 or (teto is not None and v > teto)):
                out.append(_item("error", f"{p}.{k}", "Percentual acima de 100%" if v >= 0 else "Valor negativo"))
        if sfh.get("max_term_months") is not None and sfh["max_term_months"] <= 0:
            out.append(_item("error", f"{p}.max_term_months", "Prazo deve ser maior que zero"))
    out += _validate_eligibility(rs)
    por_prog = {}
    for b in rs["brackets"]:
        por_prog.setdefault(b["program"], []).append(b)
    for lista in por_prog.values():
        lista = sorted(lista, key=lambda x: x["income_min_cents"])
        for a, b in zip(lista, lista[1:]):
            if b["income_min_cents"] <= a["income_max_cents"]:
                out.append(_item("error", f"brackets[{b['id']}].income_min_cents",
                                 f"Sobreposição com a faixa {a['id']}"))
            elif b["income_min_cents"] - a["income_max_cents"] > 1:
                out.append(_item("warning", f"brackets[{b['id']}].income_min_cents",
                                 f"Lacuna de renda após a faixa {a['id']}"))
    return out


NOTICE_WHEN = ("mcmv", "novo", "usado")


def _validate_eligibility(rs: dict) -> list[dict]:
    """Bloco opcional (dados v2 não o têm)."""
    el = rs.get("eligibility")
    if el is None:
        return []
    out = []
    progs = {p["id"] for p in rs["programs"]}
    for key in ("owns_nearby_property", "prior_subsidy"):
        q = el.get(key)
        if q is not None and not str(q["question"]).strip():
            out.append(_item("error", f"eligibility.{key}.question", "Pergunta vazia"))
    owns = el.get("owns_nearby_property")
    if owns is not None and (not owns["excludes"] or not set(owns["excludes"]) <= progs):
        out.append(_item("error", "eligibility.owns_nearby_property.excludes", "Programa excluído inexistente"))
    prior = el.get("prior_subsidy")
    if prior is not None and prior["effect"] != "subsidy_only":
        out.append(_item("error", "eligibility.prior_subsidy.effect", "Efeito desconhecido"))
    ids = set()
    for n in el.get("notices", []):
        p = f"eligibility.notices[{n['id']}]"
        if n["id"] in ids:
            out.append(_item("error", f"{p}.id", f"Id duplicado: {n['id']}"))
        ids.add(n["id"])
        if n["when"] not in NOTICE_WHEN:
            out.append(_item("error", f"{p}.when", "Quando mostrar deve ser mcmv, novo ou usado"))
        if not str(n["title"]).strip():
            out.append(_item("error", f"{p}.title", "Título vazio"))
        if not isinstance(n["body"], list):
            out.append(_item("error", f"{p}.body", "Texto deve ser uma lista de linhas"))
        n["meta"]["status"]  # estrutura: KeyError vira 422 em _structural
    return out


def sbpe_regime(rs: dict, property_value_cents: int | None) -> dict:
    """SFH até o teto (inclusivo); acima, SFI. Sem valor: teto do SFH como referência."""
    sbpe = next((p for p in rs["programs"] if p["id"] == "sbpe"), {})
    regimes = sbpe.get("regimes") or {}
    sfh = regimes.get("sfh") or {}
    teto = sfh.get("property_limit_cents")
    if property_value_cents is None or teto is None:
        return {"regime": None, "property_limit_cents": teto, "unlimited": False,
                "status": sfh["meta"]["status"] if teto is not None else "pending", "fgts_allowed": None}
    key = "sfh" if property_value_cents <= teto else "sfi"
    r = regimes.get(key)
    if r is None:  # SFI não configurado
        return {"regime": key, "property_limit_cents": None, "unlimited": False,
                "status": "pending", "fgts_allowed": None}
    return {"regime": key, "property_limit_cents": r.get("property_limit_cents"),
            "unlimited": bool(r.get("unlimited")), "status": r["meta"]["status"],
            "fgts_allowed": r.get("fgts_allowed")}


def _eligibility(rs: dict, has_bracket: bool, owns_nearby_property: bool | None) -> dict:
    """R1: imóvel na região exclui programas. None = não respondido (resultado de hoje, MCMV "a confirmar")."""
    owns = (rs.get("eligibility") or {}).get("owns_nearby_property")
    excluded = set(owns["excludes"]) if owns and owns_nearby_property else set()
    status = None if not owns else "pending" if owns_nearby_property is None else owns["meta"]["status"]
    return {"mcmv": has_bracket and "mcmv" not in excluded,
            "excluded_by": ["owns_nearby_property"] if excluded else [],
            "excluded_programs": sorted(excluded),
            "reasons": [owns["reason"]] if excluded else [], "status": status}


def classify(rs: dict, income_cents: int, region: str, cotista: bool, cell: str,
             property_value_cents: int | None = None, owns_nearby_property: bool | None = None,
             property_condition: str | None = None, prior_subsidy: bool | None = None) -> dict:
    b = find_bracket(rs, income_cents)
    sub = rs["subsidy"]
    el = rs.get("eligibility") or {}
    elig = _eligibility(rs, b is not None, owns_nearby_property)
    excluded = set(elig["excluded_programs"])
    alts = []
    for p in rs["programs"]:
        if (p["id"] == "pro_cotista" and not cotista) or p["id"] in excluded:
            continue
        if "rate_bps" in p:
            alt = {"program": p["id"], "rate_bps": p["rate_bps"],
                   "property_limit_cents": p.get("property_limit_cents"),
                   "status": p["meta"]["status"], "requires_cotista": p["id"] == "pro_cotista"}
            if p["id"] == "sbpe":
                reg = sbpe_regime(rs, property_value_cents)
                alt.update(regime=reg, property_limit_cents=reg["property_limit_cents"], unlimited=reg["unlimited"])
            alts.append(alt)
    ask_prior = elig["mcmv"] and "prior_subsidy" in el
    lost = bool(ask_prior and prior_subsidy)
    tags = {"mcmv"} if elig["mcmv"] else set()
    if property_condition in ("novo", "usado"):
        tags.add(property_condition)
    notices = [{"id": n["id"], "title": n["title"], "body": n["body"], "when": n["when"],
                "status": n["meta"]["status"]} for n in el.get("notices", []) if n["when"] in tags]
    # Bracket, taxa e limite seguem calculados mesmo fora do MCMV (referência; o motivo fica em eligibility).
    return {"bracket": b,
            "rate": rate_for(rs, b, region, cotista) if b else None,
            "property_limit": property_limit(rs, b, cell) if b else None,
            "subsidy": {"reference_eligible": income_cents <= sub["income_limit_cents"] and not excluded and not lost,
                        "lost_by_prior": lost, "guaranteed": False, "status": sub["meta"]["status"]},
            "alternatives": alts,
            "above_mcmv": income_cents > max(x["income_max_cents"] for x in rs["brackets"]),
            "eligibility": elig, "ask_prior_subsidy": ask_prior, "notices": notices}


def resolve_snapshot(rs: dict, region: str, cell: str, municipality: dict | None = None) -> dict:
    rows = [{**b, "rate": rate_for(rs, b, region, False), "property_limit": property_limit(rs, b, cell)}
            for b in rs["brackets"]]
    cents = (municipality or {}).get("tax_exemption_limit_cents")
    if cents is None:
        isencao = {"cents": None, "source": (municipality or {}).get("source", ""),
                   "message": "Limite de isenção não configurado — consulte a legislação municipal."}
    else:
        isencao = {"cents": cents, "source": municipality.get("source", ""), "message": ""}
    m = rs["urban_matrix"]
    return {"label": rs["label"], "seed_version": rs["seed_version"], "updated_at": None,
            "region": region, "cell": cell, "cell_label": cell_label(rs, cell),
            "rows": rows, "matrix": m, "programs": rs["programs"], "subsidy": rs["subsidy"],
            "tax_exemption": isencao, "notes": rs["notes"], "eligibility": rs.get("eligibility"),
            "issues": validate(rs)}


def _pares(old, new):
    """Pareia filhos de dict/list: (chave, old, new, rótulo do caminho); listas com `id` casam por id."""
    if isinstance(new, dict):
        for k in new:
            yield k, old.get(k), new[k], f".{k}"
    else:
        if all(isinstance(x, dict) and "id" in x for x in new):
            antigos = {x["id"]: x for x in old if isinstance(x, dict) and "id" in x}
            for i, x in enumerate(new):
                yield i, antigos.get(x["id"]), x, f"[{x['id']}]"
        else:
            for i, x in enumerate(new):
                yield i, old[i] if i < len(old) else None, x, f"[{i}]"


def _own(x):
    """Conteúdo do objeto sem `meta` e sem sub-objetos que carregam o próprio `meta`."""
    if isinstance(x, dict):
        return {k: _own(v) for k, v in x.items() if k != "meta" and not (isinstance(v, dict) and "meta" in v)}
    if isinstance(x, list):
        return [_own(v) for v in x]
    return x


def mark_user_changes(old: dict, new: dict) -> dict:
    out = copy.deepcopy(new)

    def mark_new(n):
        # Item novo: todo `meta` aninhado (ex.: limite fixo copiado) vira "user", salvo "pending".
        if isinstance(n, dict):
            if isinstance(n.get("meta"), dict) and n["meta"].get("status") != "pending":
                n["meta"]["status"] = "user"
            for v in n.values():
                mark_new(v)
        elif isinstance(n, list):
            for v in n:
                mark_new(v)

    def walk(o, n):
        if o is None:
            mark_new(n)
        elif isinstance(n, dict) and isinstance(n.get("meta"), dict) and isinstance(o, dict) \
                and isinstance(o.get("meta"), dict):
            if _own(o) != _own(n) and o["meta"].get("status") == n["meta"].get("status"):
                n["meta"]["status"] = "user"
        if isinstance(n, (dict, list)) and type(o) is type(n):
            for _, co, cn, _ in _pares(o, n):
                walk(co, cn)

    walk(old, out)
    m, om = out["urban_matrix"], old["urban_matrix"]
    for c, v in m["limits_cents"].items():
        if (c not in om["limits_cents"] or om["limits_cents"][c] != v) \
                and m["cell_status"].get(c) == om["cell_status"].get(c):
            m["cell_status"][c] = "user"
    return out


def diff(old: dict, new: dict) -> list[dict]:
    out = []

    def walk(o, n, path):
        if isinstance(n, (dict, list)) and type(o) is type(n):
            for _, co, cn, lbl in _pares(o, n):
                walk(co, cn, path + (lbl if lbl.startswith("[") else lbl if path else lbl[1:]))
            # itens removidos
            if isinstance(o, dict):
                for k in o.keys() - n.keys():
                    out.append({"path": f"{path}.{k}" if path else k, "old": o[k], "new": None})
            elif len(o) > len(n) and not all(isinstance(x, dict) and "id" in x for x in n):
                for i in range(len(n), len(o)):
                    out.append({"path": f"{path}[{i}]", "old": o[i], "new": None})
            else:
                ids = {x["id"] for x in n if isinstance(x, dict) and "id" in x}
                for x in o:
                    if isinstance(x, dict) and "id" in x and x["id"] not in ids:
                        out.append({"path": f"{path}[{x['id']}]", "old": x, "new": None})
        elif o != n:
            out.append({"path": path, "old": o, "new": n})

    walk(old, new, "")
    return out
