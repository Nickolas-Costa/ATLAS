"""
Gerenciador de Banco de Dados SQLite Relacional Local (100% Offline com Suporte a Sessões e Exclusão Total)
"""

import sqlite3
import json
from typing import List, Optional, Dict, Any, Callable
from pathlib import Path
import config
from core.models import DocumentMetadata, DocumentChunk


class _ManagedConnection(sqlite3.Connection):
    def __exit__(self, exc_type, exc_value, traceback):
        try:
            return super().__exit__(exc_type, exc_value, traceback)
        finally:
            self.close()


class DatabaseManager:
    def __init__(self, db_path: Path = config.DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=5.0, factory=_ManagedConnection)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 5000")
        conn.execute("PRAGMA journal_mode = WAL")
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()

            # Tabela de Documentos / Normativos
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS documents (
                    doc_id TEXT PRIMARY KEY,
                    code TEXT NOT NULL,
                    friendly_name TEXT NOT NULL,
                    title TEXT NOT NULL,
                    category TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    version_label TEXT NOT NULL,
                    effective_date TEXT NOT NULL,
                    filename TEXT NOT NULL,
                    file_path TEXT NOT NULL,
                    file_type TEXT NOT NULL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    superseded_by TEXT,
                    total_pages INTEGER DEFAULT 1,
                    total_chunks INTEGER DEFAULT 0
                )
            """)

            # Tabela de Chunks
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    doc_code TEXT NOT NULL,
                    friendly_name TEXT NOT NULL,
                    doc_title TEXT NOT NULL,
                    version INTEGER NOT NULL,
                    version_label TEXT NOT NULL,
                    effective_date TEXT NOT NULL,
                    page_number INTEGER NOT NULL,
                    section_title TEXT NOT NULL,
                    content TEXT NOT NULL,
                    table_content TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(doc_id) REFERENCES documents(doc_id)
                )
            """)

            # Tabela de Sessões de Chat (Estilo ChatGPT)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_sessions (
                    session_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
            """)

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS chat_messages (
                    message_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    sender TEXT NOT NULL,
                    text TEXT NOT NULL,
                    final_decision TEXT,
                    citations_json TEXT,
                    timestamp TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES chat_sessions(session_id)
                )
            """)

            # Tabela de Auditoria
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_logs (
                    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    confidence REAL,
                    is_grounded INTEGER,
                    citations_json TEXT,
                    processing_time_ms REAL,
                    timestamp TEXT NOT NULL
                )
            """)

            # Glossário operacional (dados de domínio)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS glossary (
                    term TEXT PRIMARY KEY,
                    definition TEXT NOT NULL,
                    category TEXT DEFAULT 'Geral'
                )
            """)

            # Profissões aceitas (lista editável in-app: formal/informal)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS professions (
                    prof_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'formal',
                    keywords TEXT DEFAULT '',
                    code TEXT DEFAULT '',
                    synonyms TEXT DEFAULT '',
                    source TEXT DEFAULT 'official',
                    created_at TEXT NOT NULL,
                    UNIQUE(name, category)
                )
            """)
            self._migrate_professions_schema(cursor)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_doc_friendly ON documents(friendly_name)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_doc_code ON documents(code)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_chunk_active ON chunks(is_active)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_chat_session ON chat_messages(session_id)")

            conn.commit()

        self._seed_glossary()

    def _migrate_professions_schema(self, cursor):
        """UNIQUE(name) -> UNIQUE(name, category); mesma profissão vale nas duas."""
        cursor.execute("SELECT sql FROM sqlite_master WHERE name = 'professions'")
        row = cursor.fetchone()
        if not (row and "UNIQUE(name, category)" in (row["sql"] or "").replace('"', "")):
            old_cols = [r[1] for r in cursor.execute("PRAGMA table_info(professions)").fetchall()]
            new_cols = ["prof_id", "name", "category", "keywords", "code", "synonyms", "source", "created_at"]
            keep = [c for c in new_cols if c in old_cols]
            cursor.execute("ALTER TABLE professions RENAME TO professions_legacy")
            cursor.execute("""
                CREATE TABLE professions (
                    prof_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'formal',
                    keywords TEXT DEFAULT '',
                    code TEXT DEFAULT '',
                    synonyms TEXT DEFAULT '',
                    source TEXT DEFAULT 'official',
                    created_at TEXT NOT NULL,
                    UNIQUE(name, category)
                )
            """)
            cols = ", ".join(keep)
            cursor.execute(f"INSERT INTO professions ({cols}) SELECT {cols} FROM professions_legacy")
            cursor.execute("DROP TABLE professions_legacy")
        # Coluna de origem (official/user) em bancos já migrados.
        cols_now = [r[1] for r in cursor.execute("PRAGMA table_info(professions)").fetchall()]
        if "source" not in cols_now:
            cursor.execute("ALTER TABLE professions ADD COLUMN source TEXT DEFAULT 'official'")

    def _seed_glossary(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) FROM glossary")
            if cursor.fetchone()[0] == 0:
                for term, definition in config.ATLAS_GLOSSARY.items():
                    cursor.execute("INSERT OR REPLACE INTO glossary (term, definition) VALUES (?, ?)", (term, definition))
                conn.commit()

    # --- Glossário editável (CRUD) ---

    def list_glossary(self) -> Dict[str, str]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT term, definition FROM glossary ORDER BY term ASC")
            return {row["term"]: row["definition"] for row in cursor.fetchall()}

    def add_glossary_term(self, term: str, definition: str, category: str = "Geral"):
        import sqlite3 as _sqlite3

        with self._get_connection() as conn:
            try:
                conn.execute(
                    "INSERT INTO glossary (term, definition, category) VALUES (?, ?, ?)",
                    (term, definition, category),
                )
                conn.commit()
            except _sqlite3.IntegrityError as exc:
                raise ValueError(f"Sigla '{term}' já existe") from exc

    def update_glossary_term(self, term: str, new_term: str, definition: Optional[str]) -> Dict[str, str]:
        import sqlite3 as _sqlite3

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT definition FROM glossary WHERE term = ?", (term,))
            row = cursor.fetchone()
            if row is None:
                raise ValueError(f"Sigla '{term}' não encontrada")
            final_def = definition if definition is not None else row["definition"]
            try:
                if new_term != term:
                    cursor.execute("DELETE FROM glossary WHERE term = ?", (term,))
                    cursor.execute(
                        "INSERT INTO glossary (term, definition) VALUES (?, ?)",
                        (new_term, final_def),
                    )
                else:
                    cursor.execute(
                        "UPDATE glossary SET definition = ? WHERE term = ?",
                        (final_def, term),
                    )
                conn.commit()
            except _sqlite3.IntegrityError as exc:
                raise ValueError(f"Sigla '{new_term}' já existe") from exc
            return {"term": new_term, "definition": final_def}

    def delete_glossary_term(self, term: str) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM glossary WHERE term = ?", (term,))
            conn.commit()
            return cursor.rowcount > 0

    # --- Profissões aceitas (CRUD) ---

    def list_professions(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT prof_id, name, category, keywords, "
                "COALESCE(code, '') AS code, COALESCE(synonyms, '') AS synonyms, "
                "COALESCE(source, 'official') AS source "
                "FROM professions ORDER BY category ASC, name ASC"
            )
            return [dict(row) for row in cursor.fetchall()]

    def add_profession(
        self, name: str, category: str, keywords: str = "",
        code: str = "", synonyms: str = "", source: str = "user",
    ) -> int:
        import sqlite3 as _sqlite3
        from datetime import datetime

        with self._get_connection() as conn:
            try:
                cursor = conn.cursor()
                cursor.execute(
                    "INSERT INTO professions (name, category, keywords, code, synonyms, source, created_at) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (name, category, keywords, code, synonyms, source, datetime.now().isoformat()),
                )
                conn.commit()
                return int(cursor.lastrowid)
            except _sqlite3.IntegrityError as exc:
                raise ValueError(f"Profissão '{name}' já existe") from exc

    def restore_professions_official(self) -> Dict[str, int]:
        """Apaga só as do usuário; oficiais faltantes voltam via seed."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM professions WHERE COALESCE(source, 'official') <> 'official'")
            removed = cursor.rowcount
            conn.commit()
            return {"removed_user": removed}

    def update_profession(
        self, prof_id: int, name: str, category: str, keywords: str,
        code: str = "", synonyms: str = "",
    ) -> Dict[str, Any]:
        import sqlite3 as _sqlite3

        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT prof_id FROM professions WHERE prof_id = ?", (prof_id,))
            if cursor.fetchone() is None:
                raise ValueError("Profissão não encontrada")
            try:
                cursor.execute(
                    "UPDATE professions SET name = ?, category = ?, keywords = ?, "
                    "code = ?, synonyms = ? WHERE prof_id = ?",
                    (name, category, keywords, code, synonyms, prof_id),
                )
                conn.commit()
            except _sqlite3.IntegrityError as exc:
                raise ValueError(f"Profissão '{name}' já existe") from exc
            return {"prof_id": prof_id, "name": name, "category": category,
                    "keywords": keywords, "code": code, "synonyms": synonyms}

    def delete_profession(self, prof_id: int) -> bool:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM professions WHERE prof_id = ?", (prof_id,))
            conn.commit()
            return cursor.rowcount > 0

    # --- Operações de Documentos & Purge Total ---

    def insert_document(self, doc: DocumentMetadata):
        with self._get_connection() as conn:
            self._insert_document(conn, doc)
            conn.commit()

    def _insert_document(self, conn: sqlite3.Connection, doc: DocumentMetadata):
        conn.execute("""
                INSERT INTO documents (
                    doc_id, code, friendly_name, title, category, version, version_label,
                    effective_date, filename, file_path, file_type, is_active,
                    created_at, superseded_by, total_pages, total_chunks
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
                doc.doc_id, doc.code, doc.friendly_name, doc.title, doc.category, doc.version,
                doc.version_label, doc.effective_date, doc.filename, doc.file_path,
                doc.file_type, 1 if doc.is_active else 0, doc.created_at,
                doc.superseded_by, doc.total_pages, doc.total_chunks
        ))

    def find_latest_by_friendly_name_or_code(self, identifier: str) -> Optional[DocumentMetadata]:
        """Busca a versão ativa pelo Nome Amigável ou Código."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM documents 
                WHERE (UPPER(friendly_name) = UPPER(?) OR UPPER(code) = UPPER(?)) AND is_active = 1
                ORDER BY version DESC LIMIT 1
            """, (identifier, identifier))
            row = cursor.fetchone()
            if row:
                return self._row_to_doc(row)
            return None

    def get_document_by_code(self, code: str) -> Optional[DocumentMetadata]:
        """Busca documento ativo pelo código exato (para o visualizador)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM documents WHERE UPPER(code) = UPPER(?) AND is_active = 1 "
                "ORDER BY version DESC LIMIT 1",
                (code.strip(),),
            )
            row = cursor.fetchone()
            return self._row_to_doc(row) if row else None

    def get_chunks_by_doc(self, doc_id: str) -> List[Dict[str, Any]]:
        """Trechos ordenados de um documento (para o visualizador)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT chunk_id, doc_code, friendly_name, doc_title, version_label, "
                "effective_date, page_number, section_title, content "
                "FROM chunks WHERE doc_id = ? AND is_active = 1 "
                "ORDER BY page_number ASC, rowid ASC",  # chunk_id termina em hash aleatório
                (doc_id,),
            )
            return [dict(row) for row in cursor.fetchall()]

    def purge_document_and_chunks(self, doc_id: str):
        """Exclusão total e imediata do documento antigo do banco relacional e arquivo em disco."""
        file_path = None
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT file_path FROM documents WHERE doc_id = ?", (doc_id,))
            row = cursor.fetchone()
            file_path = row["file_path"] if row else None
            cursor.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            cursor.execute("DELETE FROM documents WHERE doc_id = ?", (doc_id,))
            conn.commit()
        if file_path:
            try:
                fpath = Path(file_path)
                if fpath.exists():
                    fpath.unlink()
            except OSError as exc:
                print(f"[Purge] Aviso ao remover arquivo antigo do disco: {exc}")

    def replace_document_and_chunks(
        self,
        doc: DocumentMetadata,
        chunks: List[DocumentChunk],
        old_doc_id: Optional[str] = None,
        before_commit: Optional[Callable[[], None]] = None,
    ) -> None:
        """Troca documento e chunks em uma única transação SQLite."""
        conn = self._get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE")
            self._insert_document(conn, doc)
            self._insert_chunks(conn, chunks)
            if old_doc_id:
                conn.execute("DELETE FROM chunks WHERE doc_id = ?", (old_doc_id,))
                conn.execute("DELETE FROM documents WHERE doc_id = ?", (old_doc_id,))
            if before_commit:
                before_commit()
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def list_documents(self, include_superseded: bool = False) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if include_superseded:
                cursor.execute("SELECT * FROM documents ORDER BY friendly_name ASC, version DESC")
            else:
                cursor.execute("SELECT * FROM documents WHERE is_active = 1 ORDER BY friendly_name ASC")
            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def _row_to_doc(self, row: sqlite3.Row) -> DocumentMetadata:
        return DocumentMetadata(
            doc_id=row["doc_id"], code=row["code"], friendly_name=row["friendly_name"],
            title=row["title"], category=row["category"], version=row["version"],
            version_label=row["version_label"], effective_date=row["effective_date"],
            filename=row["filename"], file_path=row["file_path"],
            file_type=row["file_type"], is_active=bool(row["is_active"]),
            created_at=row["created_at"], superseded_by=row["superseded_by"],
            total_pages=row["total_pages"], total_chunks=row["total_chunks"]
        )

    # --- Operações de Chunks ---

    def insert_chunks(self, chunks: List[DocumentChunk]):
        with self._get_connection() as conn:
            self._insert_chunks(conn, chunks)
            conn.commit()

    def _insert_chunks(self, conn: sqlite3.Connection, chunks: List[DocumentChunk]):
        conn.executemany("""
                INSERT INTO chunks (
                    chunk_id, doc_id, doc_code, friendly_name, doc_title, version, version_label,
                    effective_date, page_number, section_title, content,
                    table_content, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
                (
                    c.chunk_id, c.doc_id, c.doc_code, c.friendly_name, c.doc_title, c.version,
                    c.version_label, c.effective_date, c.page_number, c.section_title,
                    c.content, c.table_content, 1 if c.is_active else 0, c.created_at
                ) for c in chunks
        ])

    def search_all_text_chunks(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Busca direta do Atlas Search retornando correspondências exatas em todo o texto."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            like_pattern = f"%{query}%"
            cursor.execute("""
                SELECT c.*, d.title as doc_full_title 
                FROM chunks c
                JOIN documents d ON c.doc_id = d.doc_id
                WHERE c.is_active = 1 AND (c.content LIKE ? OR c.section_title LIKE ? OR c.friendly_name LIKE ? OR c.doc_code LIKE ?)
                ORDER BY 
                    CASE 
                        WHEN UPPER(c.friendly_name) LIKE UPPER(?) THEN 1
                        WHEN UPPER(c.doc_code) LIKE UPPER(?) THEN 2
                        WHEN UPPER(c.section_title) LIKE UPPER(?) THEN 3
                        ELSE 4
                    END ASC,
                    c.page_number ASC
                LIMIT ?
            """, (like_pattern, like_pattern, like_pattern, like_pattern, like_pattern, like_pattern, like_pattern, limit))
            rows = cursor.fetchall()
            return [dict(r) for r in rows]

    # --- Operações de Sessões de Chat (Estilo ChatGPT) ---

    def create_chat_session(self, session_id: str, title: str):
        from datetime import datetime
        now = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO chat_sessions (session_id, title, created_at, updated_at)
                VALUES (?, ?, ?, ?)
            """, (session_id, title, now, now))
            conn.commit()

    def list_chat_sessions(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM chat_sessions ORDER BY updated_at DESC")
            return [dict(r) for r in cursor.fetchall()]

    def save_chat_message(self, session_id: str, sender: str, text: str, final_decision: str = None, citations: list = None):
        from datetime import datetime
        now = datetime.now().isoformat()
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO chat_messages (session_id, sender, text, final_decision, citations_json, timestamp)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                session_id, sender, text, final_decision,
                json.dumps(citations or [], ensure_ascii=False), now
            ))
            cursor.execute("UPDATE chat_sessions SET updated_at = ? WHERE session_id = ?", (now, session_id))
            conn.commit()

    def get_session_messages(self, session_id: str) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM chat_messages WHERE session_id = ? ORDER BY message_id ASC", (session_id,))
            rows = cursor.fetchall()
            results = []
            for r in rows:
                item = dict(r)
                if item.get("citations_json"):
                    try:
                        item["citations"] = json.loads(item["citations_json"])
                    except Exception:
                        item["citations"] = []
                results.append(item)
            return results

    def delete_chat_session(self, session_id: str):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM chat_messages WHERE session_id = ?", (session_id,))
            cursor.execute("DELETE FROM chat_sessions WHERE session_id = ?", (session_id,))
            conn.commit()

    def delete_all_chat_sessions(self) -> int:
        """Remove absolutamente todas as mensagens e sessões de chat."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM chat_messages")
            cursor.execute("DELETE FROM chat_sessions")
            conn.commit()
            return cursor.rowcount

    def prune_empty_sessions(self) -> int:
        """Remove sessões sem nenhuma mensagem (consultas vazias nunca salvas)."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM chat_sessions WHERE session_id NOT IN "
                "(SELECT DISTINCT session_id FROM chat_messages)"
            )
            conn.commit()
            return cursor.rowcount

    # --- Auditoria ---

    def log_query(self, query: str, answer: str, confidence: float, is_grounded: bool, citations: list, elapsed_ms: float):
        from datetime import datetime
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO audit_logs (query, answer, confidence, is_grounded, citations_json, processing_time_ms, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                query, answer, confidence, 1 if is_grounded else 0,
                json.dumps(citations, ensure_ascii=False), elapsed_ms,
                datetime.now().isoformat()
            ))
            conn.commit()

    def get_audit_logs(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?", (limit,))
            rows = cursor.fetchall()
            results = []
            for r in rows:
                item = dict(r)
                if item.get("citations_json"):
                    try:
                        item["citations"] = json.loads(item["citations_json"])
                    except Exception:
                        item["citations"] = []
                results.append(item)
            return results
