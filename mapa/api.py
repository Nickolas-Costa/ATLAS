"""Rotas /api/mapa/*: delegadas pelo servidor local (já autenticadas por _guard_api)."""

import os
import re
import threading

import config
from mapa import engine
from mapa.store import MapaStore, MapaValidationError

_lock = threading.Lock()
_BRAND_RE = re.compile(r"^[a-z0-9-]+\.(svg|png|woff2|ttf|otf)$")
_FONT_RE = re.compile(r"^[a-z0-9-]+\.(woff2|ttf|otf)$")
_MIME = {"svg": "image/svg+xml", "png": "image/png", "woff2": "font/woff2",
         "ttf": "font/ttf", "otf": "font/otf"}


class NotFound(Exception):
    """Item inexistente (404); KeyError de payload malformado não passa por aqui."""


def _found(fn, *args):
    try:
        return fn(*args)
    except KeyError:
        raise NotFound from None


def get_store(server) -> MapaStore:
    store = getattr(server, "_mapa_store", None)
    if store is None:
        with _lock:
            store = getattr(server, "_mapa_store", None)
            if store is None:
                store = MapaStore(server.assistant.db.db_path)
                store.active()  # semeia a v1 uma única vez, dentro do lock
                server._mapa_store = store
    return store


def _param(params, key, default=None):
    return params.get(key, [default])[0]


def _int(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"{label} inválido")
    try:
        return int(value)
    except ValueError:
        raise ValueError(f"{label} inválido") from None


def _check_cell(rs, cell):
    if cell not in rs["urban_matrix"]["limits_cents"]:
        raise ValueError("Célula inválida")
    return cell


def _check_region(rs, region):
    if region not in [r["id"] for r in rs["regions"]]:
        raise ValueError("Região inválida")
    return region


def _brand_file(name):
    if not _BRAND_RE.match(name or ""):
        raise ValueError("Nome de arquivo inválido")
    root = config.BRAND_DIR.resolve()
    path = (root / name).resolve()
    path.relative_to(root)  # ValueError (400) se escapar da pasta
    return path


def _brand_status():
    root = config.BRAND_DIR
    names = sorted(p.name for p in root.iterdir() if p.is_file()) if root.is_dir() else []

    def first(prefix):
        return next((n for n in (f"{prefix}.svg", f"{prefix}.png") if n in names), None)

    return {"caixa_logo": first("caixa-logo"), "partner_logo": first("parceiro-logo"),
            "fonts": [n for n in names if _FONT_RE.match(n)]}


def _snapshot(store, params):
    active = store.active()
    rs = active["payload"]
    mun = None
    mid = _param(params, "municipality_id")
    if mid:
        mun = next((m for m in store.list_municipalities() if m["id"] == _int(mid, "municipality_id")), None)
        if mun is None:
            raise NotFound
    region = _param(params, "region") or (mun["region"] if mun else "nne")
    cell = _param(params, "cell") or (mun["hierarchy"] + mun["population_band"] if mun
                                      else rs["urban_matrix"]["default_cell"])
    snap = engine.resolve_snapshot(rs, _check_region(rs, region), _check_cell(rs, cell), mun)
    snap["updated_at"] = active["created_at"]
    return snap


def handle_get(handler, path, params):
    try:
        _get(handler, path[len("/api/mapa/"):], params)
    except MapaValidationError as exc:
        handler._json({"error": "Regras inválidas", "issues": exc.issues}, 422)
    except NotFound:
        handler._json({"error": "Item não encontrado"}, 404)


def _get(handler, route, params):
    store = get_store(handler.server)
    if route == "snapshot":
        handler._json(_snapshot(store, params))
    elif route == "ruleset":
        v = _param(params, "version")
        handler._json(_found(store.get_version, _int(v, "version")) if v else store.active())
    elif route == "diff":
        a, b = (_found(store.get_version, _int(_param(params, k), k))["payload"] for k in ("from", "to"))
        handler._json({"diff": engine.diff(a, b)})
    elif route == "history":
        handler._json({"history": store.history()})
    elif route == "seed-update":
        handler._json({"update": store.seed_update()})
    elif route == "municipalities":
        handler._json({"municipalities": store.list_municipalities()})
    elif route == "materials":
        handler._json({"materials": store.list_materials()})
    elif route == "brand-status":
        handler._json(_brand_status())
    elif route == "brand":
        file = _brand_file(_param(params, "name", ""))
        if not file.is_file():
            handler._json({"error": "Arquivo não encontrado"}, 404)
            return
        handler._headers(200, _MIME[file.suffix[1:]])
        handler.wfile.write(file.read_bytes())
    else:
        handler._json({"error": "Endpoint não encontrado"}, 404)


def handle_post(handler, path, payload):
    try:
        _post(handler, path[len("/api/mapa/"):], payload)
    except MapaValidationError as exc:
        handler._json({"error": "Regras inválidas", "issues": exc.issues}, 422)
    except NotFound:
        handler._json({"error": "Item não encontrado"}, 404)


def _delete(handler, fn, payload):
    if not fn(_int(payload.get("id"), "id")):
        raise NotFound
    handler._json({"status": "deleted"})


def _post(handler, route, payload):
    store = get_store(handler.server)
    if route == "ruleset/validate":
        handler._json({"issues": MapaStore._structural(engine.validate, payload.get("payload"))})
    elif route == "ruleset/save":
        handler._json(store.save(payload.get("payload"), str(payload.get("note") or "")[:200]))
    elif route == "ruleset/restore-default":
        handler._json(store.restore_default())
    elif route == "ruleset/restore-version":
        handler._json(_found(store.restore_version, _int(payload.get("version"), "version")))
    elif route == "classify":
        rs = store.active()["payload"]
        income = payload.get("income_cents")
        if isinstance(income, bool) or not isinstance(income, int) or income < 0:
            raise ValueError("Renda inválida")
        if not isinstance(payload.get("cotista"), bool):
            raise ValueError("cotista deve ser verdadeiro ou falso")
        value = payload.get("property_value_cents")
        if value is not None and (isinstance(value, bool) or not isinstance(value, int) or value < 0):
            raise ValueError("Valor do imóvel inválido")
        for k in ("owns_nearby_property", "prior_subsidy"):
            if payload.get(k) is not None and not isinstance(payload[k], bool):
                raise ValueError(f"{k} deve ser verdadeiro, falso ou nulo")
        cond = payload.get("property_condition")
        if cond not in ("novo", "usado", None):
            raise ValueError("property_condition deve ser novo, usado ou nulo")
        handler._json(engine.classify(rs, income, _check_region(rs, payload.get("region")),
                                      payload["cotista"], _check_cell(rs, payload.get("cell")), value,
                                      payload.get("owns_nearby_property"), cond, payload.get("prior_subsidy")))
    elif route == "municipalities/save":
        handler._json(_found(store.upsert_municipality, payload))
    elif route == "municipalities/delete":
        _delete(handler, store.delete_municipality, payload)
    elif route == "materials/save":
        handler._json(_found(store.save_material, payload))
    elif route == "materials/delete":
        _delete(handler, store.delete_material, payload)
    elif route == "brand/open-folder":
        config.BRAND_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(config.BRAND_DIR))  # noqa: S606 (Windows); caminho fixo do app
        except OSError as exc:
            raise ValueError(f"Não foi possível abrir a pasta: {exc}") from exc
        handler._json({"status": "opened", "path": str(config.BRAND_DIR)})
    else:
        handler._json({"error": "Endpoint não encontrado"}, 404)
