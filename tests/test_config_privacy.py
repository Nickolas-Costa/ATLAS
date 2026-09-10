"""Testes de caminhos, recursos empacotados e modo anonimo real."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config


class ConfigPathsTests(unittest.TestCase):
    def test_resource_dir_respeita_meipass(self):
        import importlib
        import sys

        fake_meipass = str(Path(tempfile.gettempdir()) / "atlas-fake-bundle")
        had_attr = hasattr(sys, "_MEIPASS")
        old_value = getattr(sys, "_MEIPASS", None)
        sys._MEIPASS = fake_meipass
        try:
            importlib.reload(config)
            self.assertEqual(config.RESOURCE_DIR, Path(fake_meipass))
            self.assertEqual(config.UI_DIR, Path(fake_meipass) / "ui")
        finally:
            if had_attr:
                sys._MEIPASS = old_value
            elif hasattr(sys, "_MEIPASS"):
                delattr(sys, "_MEIPASS")
            importlib.reload(config)

    def test_migrate_legacy_data_preserva_origem(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            legacy = tmp_path / "legacy" / "data"
            (legacy / "documents").mkdir(parents=True)
            (legacy / "atlas.sqlite").write_bytes(b"fake-db")
            (legacy / "documents" / "doc.txt").write_text("conteudo", encoding="utf-8")
            target_root = tmp_path / "target"
            with mock.patch.object(config, "DATA_ROOT", target_root), mock.patch.object(
                config, "DATA_DIR", target_root / "data"
            ), mock.patch.object(config, "DOCS_DIR", target_root / "data" / "documents"), mock.patch.object(
                config, "DB_PATH", target_root / "data" / "atlas.sqlite"
            ), mock.patch.object(
                config, "LEGACY_DATA_CANDIDATES", [legacy]
            ):
                config.DATA_DIR.mkdir(parents=True, exist_ok=True)
                config.DOCS_DIR.mkdir(parents=True, exist_ok=True)
                self.assertTrue(config.migrate_legacy_data())
                self.assertTrue((target_root / "data" / "atlas.sqlite").is_file())
                self.assertTrue((target_root / "data" / "documents" / "doc.txt").is_file())
                # Origem preservada.
                self.assertTrue((legacy / "atlas.sqlite").is_file())
                # Segunda chamada nao duplica.
                self.assertFalse(config.migrate_legacy_data())


class AnonymousModeTests(unittest.TestCase):
    def test_save_history_false_nao_persiste_nada(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            from core.crud import GlossaryManager, ProfessionsManager
            from core.database import DatabaseManager
            from core.vector_store import LocalVectorStore
            from rag.assistant import AtlasAssistant

            db = DatabaseManager(root / "atlas.sqlite")
            store = LocalVectorStore(root / "index.json")
            assistant = AtlasAssistant.__new__(AtlasAssistant)
            assistant.db = db
            assistant.vector_store = store
            assistant.glossary = GlossaryManager(db)
            assistant.professions = ProfessionsManager(db)
            from rag.retriever import HybridRetriever
            from rag.llm_engine import LocalLLMEngine

            assistant.retriever = HybridRetriever(db, store)
            assistant.llm_engine = LocalLLMEngine()
            session = assistant.create_new_chat_session("anon")
            assistant.ask("pergunta anonima de teste", session_id=session, save_history=False)
            self.assertEqual(assistant.get_chat_session_messages(session), [])
            self.assertEqual(assistant.get_audit_trail(limit=10), [])


if __name__ == "__main__":
    unittest.main()
