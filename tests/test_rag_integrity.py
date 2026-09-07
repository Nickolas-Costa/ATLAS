import json
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.database import DatabaseManager
from core.models import DocumentChunk
from core.vector_store import LocalVectorStore
from parsers.base import ArchiveSecurityError, EmptyDocumentError
from parsers.parser_factory import DocumentParserFactory
from rag.llm_engine import LocalLLMEngine
from rag.versioning import VersioningManager


def make_chunk(chunk_id="chunk-1", doc_id="doc-1", content="regra aplicável"):
    return DocumentChunk(
        chunk_id=chunk_id,
        doc_id=doc_id,
        doc_code="MN_1",
        friendly_name="Normativo",
        doc_title="Normativo de Teste",
        version=1,
        version_label="v1",
        effective_date="2026-01-01",
        page_number=1,
        section_title="Item 1",
        content=content,
    )


class RagIntegrityTests(unittest.TestCase):
    def test_empty_document_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "empty.txt"
            path.write_text("   \n", encoding="utf-8")
            with self.assertRaises(EmptyDocumentError):
                DocumentParserFactory.parse_file(path)

    def test_zip_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "unsafe.zip"
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("../escape.txt", "conteúdo")
            with self.assertRaises(ArchiveSecurityError):
                DocumentParserFactory.parse_file(path)
            self.assertFalse((Path(temp_dir).parent / "escape.txt").exists())

    def test_vector_index_has_model_metadata_and_rejects_wrong_dimension(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            index_path = Path(temp_dir) / "index.json"
            store = LocalVectorStore(index_path)
            store.add_chunks([make_chunk()])

            payload = json.loads(index_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["index_info"]["dimension"], store.embedder.output_dimension)
            self.assertEqual(payload["index_info"]["model_id"], store.embedder.model_id)

            payload["index_info"]["dimension"] += 1
            index_path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "dimensão"):
                LocalVectorStore(index_path)

    def test_similarity_threshold_and_confidence_are_bounded(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            store = LocalVectorStore(Path(temp_dir) / "index.json")
            store.vectors = {"chunk-1": [1.0] * store.embedder.output_dimension}
            store.metadata = {"chunk-1": make_chunk().to_dict()}
            store.embedder.embed_text = mock.Mock(return_value=[1.0] * store.embedder.output_dimension)

            self.assertEqual(store.search("regra", min_similarity=1.0)[0][1], 1.0)
            with self.assertRaises(ValueError):
                store.search("regra", min_similarity=1.01)

            engine = LocalLLMEngine.__new__(LocalLLMEngine)
            engine._llama_model = None
            response = engine.generate_response("consulta", [(make_chunk().to_dict(), 4.2)])
            self.assertEqual(response.confidence, 1.0)
            unsupported = engine.generate_response("consulta", [(make_chunk().to_dict(), 0.01)])
            self.assertFalse(unsupported.is_grounded)
            self.assertEqual(unsupported.confidence, 0.0)

    def test_sqlite_pragmas_and_foreign_keys(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db = DatabaseManager(Path(temp_dir) / "atlas.sqlite")
            with db._get_connection() as conn:
                self.assertEqual(conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)
                self.assertEqual(conn.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
                with self.assertRaises(sqlite3.IntegrityError):
                    conn.execute(
                        "INSERT INTO chunks VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        ("orphan", "missing", "C", "N", "T", 1, "v1", "2026", 1, "S", "C", None, 1, "now"),
                    )

    def test_invalid_replacement_preserves_current_version(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            docs_dir = root / "documents"
            docs_dir.mkdir()
            db = DatabaseManager(root / "atlas.sqlite")
            store = LocalVectorStore(root / "index.json")
            manager = VersioningManager(db, store)
            valid = root / "valid.txt"
            empty = root / "empty.txt"
            valid.write_text("MN_ABC_001\nRegra vigente de teste.", encoding="utf-8")
            empty.write_text("", encoding="utf-8")

            with mock.patch("rag.versioning.config.DOCS_DIR", docs_dir):
                first = manager.ingest_document_by_category(valid, "Teste", custom_code="MN_ABC_001")
                with self.assertRaises(EmptyDocumentError):
                    manager.ingest_document_by_category(empty, "Teste", custom_code="MN_ABC_001")
                with mock.patch.object(store, "_write_index", side_effect=OSError("disk full")):
                    with self.assertRaisesRegex(OSError, "disk full"):
                        manager.ingest_document_by_category(valid, "Teste", custom_code="MN_ABC_001")

            documents = db.list_documents(include_superseded=True)
            self.assertEqual([item["doc_id"] for item in documents], [first["doc_id"]])
            self.assertTrue(any(meta["doc_id"] == first["doc_id"] for meta in store.metadata.values()))
            self.assertEqual(len(list(docs_dir.iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
