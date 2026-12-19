"""Motor puro de enquadramento do Mapa: faixa, taxa e limite do imóvel."""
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
    desconto = next(p["cotista_discount_bps"] for p in rs["programs"] if p["id"] == bracket["program"])
    cot = normal - desconto if normal is not None and bracket["cotista_eligible"] else None
    status = _mais_fraco(meta["status"], rate.get("status", "confirmed") if rate else "pending")
    return {"normal_bps": normal, "cotista_bps": cot,
            "applied_bps": cot if cotista and cot is not None else normal,
            "status": status, "effective_status": meta["effective_status"]}


def property_limit(rs: dict, bracket: dict, cell: str) -> dict:
    pl = bracket["property_limit"]
    if pl["kind"] == "fixed":
        return {"cents": pl["cents"], "cell": None, "label": "Limite fixo da faixa",
                "status": bracket["meta"]["status"]}
    m = rs["urban_matrix"]
    if cell not in m["limits_cents"]:
        raise ValueError(f"Célula inválida: {cell}")
    h = next(x["name"] for x in m["hierarchies"] if x["id"] == cell[0])
    p = next(x["name"] for x in m["population_bands"] if x["id"] == cell[1:])
    return {"cents": m["limits_cents"][cell], "cell": cell, "label": f"{cell} · {h} · {p}",
            "status": m["cell_status"][cell] if m["limits_cents"][cell] is not None else "pending"}
