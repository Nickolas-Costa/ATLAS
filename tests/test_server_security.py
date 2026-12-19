"""Testes de seguranca da API local: auth, Host, traversal e limites."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from rag.assistant import AtlasAssistant
from server import AtlasRequestHandler, create_server


class FakeSocket:
    def __init__(self, data: bytes):
        self._data = data

    def makefile(self, *args, **kwargs):
        from io import BytesIO

        return BytesIO(self._data)


def call_handler(server, raw_request: bytes, token: str, host: str):
    handler = AtlasRequestHandler.__new__(AtlasRequestHandler)
    handler.server = server
    handler.headers = {"Host": host, "X-Atlas-Token": token, "Content-Length": "0"}
    handler.path = raw_request.decode().splitlines()[0].split()[1]
    handler.rfile = FakeSocket(b"").makefile()
    responses = []

    def fake_headers(status=200, content_type="application/json"):
        responses.append(status)

    handler._headers = fake_headers
    out = []

    class FakeWFile:
        def write(self, data):
            out.append(data)

    handler.wfile = FakeWFile()
    if handler.path.startswith("/api/"):
        if not handler._guard_api():
            return responses[0], b"".join(out)
    return responses, out


class ServerSecurityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        data_root = Path(self.tmp.name) / "Atlas"
        with mock.patch.object(config, "DATA_ROOT", data_root), mock.patch.object(
            config, "DATA_DIR", data_root / "data"
        ), mock.patch.object(config, "DOCS_DIR", data_root / "data" / "documents"), mock.patch.object(
            config, "TEMP_DIR", data_root / "temp"
        ), mock.patch.object(
            config, "VECTOR_INDEX_PATH", data_root / "data" / "vector_index.json"
        ), mock.patch.object(
            config, "DB_PATH", data_root / "data" / "atlas.sqlite"
        ):
            for folder in (config.DATA_DIR, config.DOCS_DIR, config.TEMP_DIR):
                folder.mkdir(parents=True, exist_ok=True)
            # Caminhos explícitos: os __init__ capturam config.* como default
            # na definição e ignorariam o patch acima.
            from core.crud import GlossaryManager, ProfessionsManager
            from core.database import DatabaseManager
            from core.vector_store import LocalVectorStore
            from rag.llm_engine import LocalLLMEngine
            from rag.retriever import HybridRetriever
            from rag.versioning import VersioningManager

            self.assistant = AtlasAssistant.__new__(AtlasAssistant)
            self.assistant.db = DatabaseManager(data_root / "data" / "atlas.sqlite")
            self.assistant.vector_store = LocalVectorStore(
                data_root / "data" / "vector_index.json"
            )
            self.assistant.versioning = VersioningManager(
                self.assistant.db, self.assistant.vector_store
            )
            self.assistant.retriever = HybridRetriever(
                self.assistant.db, self.assistant.vector_store
            )
            self.assistant.llm_engine = LocalLLMEngine()
            self.assistant.glossary = GlossaryManager(self.assistant.db)
            self.assistant.professions = ProfessionsManager(self.assistant.db)
        self.token = "token-de-teste"
        self.server = create_server(self.assistant, self.token, 0)
        self.addCleanup(self.server.server_close)
        self.port = self.server.server_port

    def test_api_rejeita_token_invalido(self):
        handler = AtlasRequestHandler.__new__(AtlasRequestHandler)
        handler.server = self.server
        handler.headers = {
            "Host": f"127.0.0.1:{self.port}",
            "X-Atlas-Token": "errado",
        }
        self.assertFalse(handler._authorized())

    def test_mapa_exige_token(self):
        status, _ = call_handler(
            self.server, b"GET /api/mapa/snapshot HTTP/1.1", "errado", f"127.0.0.1:{self.port}"
        )
        self.assertEqual(status, 401)

    def test_api_rejeita_host_invalido(self):
        handler = AtlasRequestHandler.__new__(AtlasRequestHandler)
        handler.server = self.server
        handler.headers = {"Host": "evil.example:80", "X-Atlas-Token": self.token}
        self.assertFalse(handler._valid_host())

    def test_static_rejeita_traversal(self):
        handler = AtlasRequestHandler.__new__(AtlasRequestHandler)
        handler.server = self.server
        handler.headers = {"Host": f"127.0.0.1:{self.port}"}
        handler.path = "/../config.py"
        captured = {}

        def fake_json(payload, status=200):
            captured["status"] = status

        def fake_headers(status=200, content_type="text/plain"):
            captured["status"] = status

        handler._json = fake_json
        handler._headers = fake_headers
        handler.wfile = mock.Mock()
        handler._serve_static(handler.path)
        self.assertEqual(captured.get("status"), 403)

    def test_metadata_invalida_e_rejeitada(self):
        with self.assertRaises(ValueError):
            AtlasRequestHandler._clean_metadata("../../evil", "Nome")
        with self.assertRaises(ValueError):
            AtlasRequestHandler._clean_metadata("C:\\Windows\\x", "Nome")

    def test_read_json_rejeita_payload_gigante(self):
        handler = AtlasRequestHandler.__new__(AtlasRequestHandler)
        handler.server = self.server
        handler.headers = {"Content-Length": str(config.MAX_REQUEST_BYTES + 1)}
        from io import BytesIO

        handler.rfile = BytesIO(b"{}")
        with self.assertRaises(OverflowError):
            handler._read_json()

    def test_read_json_rejeita_json_invalido(self):
        handler = AtlasRequestHandler.__new__(AtlasRequestHandler)
        handler.server = self.server
        handler.headers = {"Content-Length": "7"}
        from io import BytesIO

        handler.rfile = BytesIO(b"notjson")
        with self.assertRaises(ValueError):
            handler._read_json()


if __name__ == "__main__":
    unittest.main()
