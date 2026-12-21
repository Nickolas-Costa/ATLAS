"""Persistência versionada do Mapa (regras habitacionais), municípios e materiais."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from core.crud import BaseManager
from core.database import _ManagedConnection
from mapa import engine

_SCHEMA = """
CREATE TABLE IF NOT EXISTS mapa_rulesets (
    version INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 0,
    payload TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mapa_municipalities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL, uf TEXT NOT NULL, region TEXT NOT NULL,
    hierarchy TEXT NOT NULL, population_band TEXT NOT NULL,
    tax_exemption_limit_cents INTEGER,
    source TEXT NOT NULL DEFAULT '', date TEXT NOT NULL DEFAULT '', notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS mapa_materials (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    template TEXT NOT NULL, name TEXT NOT NULL,
    options TEXT NOT NULL DEFAULT '{}', updated_at TEXT NOT NULL
);
"""


class MapaValidationError(ValueError):
    def __init__(self, issues: list[dict]):
        super().__init__("; ".join(i["message"] for i in issues) or "Regras inválidas")
        self.issues = issues


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class MapaStore:
    def __init__(self, db_path: Path, seed_path: Path = engine.SEED_PATH):
        self.db_path = Path(db_path)
        self.seed_path = seed_path
        with self._conn() as conn:
            conn.executescript(_SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0, factory=_ManagedConnection)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    # --- Versões ---

    @staticmethod
    def _ruleset(row) -> dict:
        return {"version": row["version"], "created_at": row["created_at"],
                "note": row["note"], "payload": json.loads(row["payload"])}

    def _insert_version(self, payload: dict, note: str) -> dict:
        with self._conn() as conn:
            conn.execute("UPDATE mapa_rulesets SET is_active = 0")
            cur = conn.execute(
                "INSERT INTO mapa_rulesets (created_at, note, is_active, payload) VALUES (?, ?, 1, ?)",
                (_now(), note, json.dumps(payload, ensure_ascii=False)))
            row = conn.execute("SELECT * FROM mapa_rulesets WHERE version = ?", (cur.lastrowid,)).fetchone()
        return self._ruleset(row)

    def _ensure_seeded(self):
        with self._conn() as conn:
            empty = conn.execute("SELECT COUNT(*) FROM mapa_rulesets").fetchone()[0] == 0
        if empty:
            self._insert_version(engine.load_seed(self.seed_path), "Padrão inicial")

    def active(self) -> dict:
        self._ensure_seeded()
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM mapa_rulesets WHERE is_active = 1").fetchone()
        return self._ruleset(row)

    def history(self) -> list[dict]:
        self._ensure_seeded()
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM mapa_rulesets ORDER BY version DESC").fetchall()
        return [{"version": r["version"], "created_at": r["created_at"], "note": r["note"],
                 "is_active": bool(r["is_active"]),
                 "seed_version": json.loads(r["payload"]).get("seed_version")} for r in rows]

    def get_version(self, version: int) -> dict:
        self._ensure_seeded()
        with self._conn() as conn:
            row = conn.execute("SELECT * FROM mapa_rulesets WHERE version = ?", (version,)).fetchone()
        if row is None:
            raise KeyError(version)
        return self._ruleset(row)

    @staticmethod
    def _check(payload: dict):
        errors = [i for i in engine.validate(payload) if i["level"] == "error"]
        if errors:
            raise MapaValidationError(errors)
        # Dry run: regras que passam em validate mas quebrariam snapshot/classify.
        m = payload["urban_matrix"]
        region, cell = payload["regions"][0]["id"], m["default_cell"]
        engine.resolve_snapshot(payload, region, cell)
        engine.classify(payload, 0, region, True, cell)
        for cond in ("novo", "usado"):
            engine.classify(payload, 0, region, True, cell, None, False, cond, True)
            engine.classify(payload, 0, region, True, cell, None, True, cond, True)

    @staticmethod
    def _structural(fn, *args):
        """Executa fn convertendo payload malformado em MapaValidationError (422)."""
        try:
            return fn(*args)
        except (KeyError, TypeError, AttributeError, ValueError, IndexError) as exc:
            if isinstance(exc, MapaValidationError):
                raise
            key = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
            raise MapaValidationError(
                [{"level": "error", "path": str(key), "message": f"Estrutura inválida: {key}"}]) from exc

    def _commit(self, payload: dict, note: str) -> dict:
        self._structural(self._check, payload)
        return self._insert_version(payload, note)

    def save(self, payload: dict, note: str) -> dict:
        marked = self._structural(engine.mark_user_changes, self.active()["payload"], payload)
        return self._commit(marked, note)

    def restore_default(self, note: str = "Restaurado do padrão") -> dict:
        self._ensure_seeded()
        return self._commit(engine.load_seed(self.seed_path), note)

    def restore_version(self, version: int) -> dict:
        old = self.get_version(version)
        return self._commit(old["payload"], f"Restaurado da versão {version}")

    def seed_update(self) -> dict | None:
        seed = engine.load_seed(self.seed_path)
        active = self.active()["payload"]
        if seed["seed_version"] <= active.get("seed_version", 0):
            return None
        return {"seed_version": seed["seed_version"], "diff": engine.diff(active, seed)}

    # --- Municípios ---

    _MUN_COLS = ("id", "name", "uf", "region", "hierarchy", "population_band",
                 "tax_exemption_limit_cents", "source", "date", "notes")

    def list_municipalities(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM mapa_municipalities ORDER BY uf, name").fetchall()
        return [dict(r) for r in rows]

    @staticmethod
    def _clean_municipality(data: dict) -> dict:
        uf = str(data.get("uf", "")).strip().upper()
        if len(uf) != 2 or not uf.isalpha():
            raise ValueError("UF deve ter 2 letras")
        if data.get("region") not in ("nne", "demais"):
            raise ValueError("Região inválida")
        if data.get("hierarchy") not in ("A", "B", "C", "D"):
            raise ValueError("Hierarquia deve ser de A a D")
        if data.get("population_band") not in ("1", "2", "3", "4"):
            raise ValueError("Faixa populacional deve ser de 1 a 4")
        limit = data.get("tax_exemption_limit_cents")
        if limit is not None and (isinstance(limit, bool) or not isinstance(limit, int) or limit < 0):
            raise ValueError("Limite de isenção deve ser inteiro não negativo")
        opt = lambda k: str(data.get(k) or "").strip()
        return {
            "name": BaseManager.clean_label(data.get("name"), "Nome"),
            "uf": uf, "region": data["region"], "hierarchy": data["hierarchy"],
            "population_band": data["population_band"], "tax_exemption_limit_cents": limit,
            "source": BaseManager.clean_text(opt("source"), "Fonte") if opt("source") else "",
            "date": opt("date")[:20],
            "notes": BaseManager.clean_text(opt("notes"), "Notas") if opt("notes") else "",
        }

    def upsert_municipality(self, data: dict) -> dict:
        row = self._clean_municipality(data)
        cols = list(row)
        with self._conn() as conn:
            if data.get("id") is None:
                cur = conn.execute(
                    f"INSERT INTO mapa_municipalities ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                    list(row.values()))
                mid = cur.lastrowid
            else:
                mid = data["id"]
                cur = conn.execute(
                    f"UPDATE mapa_municipalities SET {','.join(c + '=?' for c in cols)} WHERE id = ?",
                    [*row.values(), mid])
                if cur.rowcount == 0:
                    raise KeyError(mid)
            out = conn.execute("SELECT * FROM mapa_municipalities WHERE id = ?", (mid,)).fetchone()
        return dict(out)

    def delete_municipality(self, mid: int) -> bool:
        with self._conn() as conn:
            return conn.execute("DELETE FROM mapa_municipalities WHERE id = ?", (mid,)).rowcount > 0

    # --- Materiais ---

    @staticmethod
    def _material(row) -> dict:
        d = dict(row)
        d["options"] = json.loads(d["options"])
        return d

    def list_materials(self) -> list[dict]:
        with self._conn() as conn:
            rows = conn.execute("SELECT * FROM mapa_materials ORDER BY name, id").fetchall()
        return [self._material(r) for r in rows]

    def save_material(self, data: dict) -> dict:
        template = BaseManager.clean_label(data.get("template"), "Modelo")
        name = BaseManager.clean_label(data.get("name"), "Nome")
        options = data.get("options") or {}
        if not isinstance(options, dict):
            raise ValueError("Opções devem ser um objeto")
        args = (template, name, json.dumps(options, ensure_ascii=False), _now())
        with self._conn() as conn:
            if data.get("id") is None:
                mid = conn.execute("INSERT INTO mapa_materials (template, name, options, updated_at) "
                                   "VALUES (?, ?, ?, ?)", args).lastrowid
            else:
                mid = data["id"]
                if conn.execute("UPDATE mapa_materials SET template=?, name=?, options=?, updated_at=? "
                                "WHERE id = ?", (*args, mid)).rowcount == 0:
                    raise KeyError(mid)
            row = conn.execute("SELECT * FROM mapa_materials WHERE id = ?", (mid,)).fetchone()
        return self._material(row)

    def delete_material(self, mid: int) -> bool:
        with self._conn() as conn:
            return conn.execute("DELETE FROM mapa_materials WHERE id = ?", (mid,)).rowcount > 0
