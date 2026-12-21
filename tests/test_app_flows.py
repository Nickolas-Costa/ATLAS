"""Teste ponta a ponta: percorre todos os botoes/fluxos do app via HTTP real.

Ordem (igual ao uso na interface):
meta -> catalog (vazio) -> load-samples -> catalog -> instant-search ->
new-session -> query (com historico) -> chat-messages -> audit ->
glossary -> upload-category -> query com filtro -> query anonima ->
delete-session -> seguranca (401/403) -> arquivos estaticos.

Mais teste de contrato UI: todo getElementById do app.js existe no index.html.
"""

import json
import re
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config
from core.crud import GlossaryManager, ProfessionsManager
from core.database import DatabaseManager
from core.vector_store import LocalVectorStore
from rag.assistant import AtlasAssistant
from rag.llm_engine import LocalLLMEngine
from rag.retriever import HybridRetriever
from rag.versioning import VersioningManager
from server import create_server

ROOT = Path(__file__).resolve().parents[1]
TEST_MANUAL_CONTENT = (
    "O limite máximo do coeficiente ZEBRA é de 42% para operações de teste.\n"
    "MANUAL DE TESTE ATLAS\n"
    "Item 7.3 do Manual de Teste Zebra: toda operação acima de 42% exige "
    "aprovação da alçada superior de testes."
)


class AtlasFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        data_root = Path(self.tmp.name) / "Atlas"
        patches = (
            mock.patch.object(config, "DATA_ROOT", data_root),
            mock.patch.object(config, "DATA_DIR", data_root / "data"),
            mock.patch.object(config, "DOCS_DIR", data_root / "data" / "documents"),
            mock.patch.object(config, "TEMP_DIR", data_root / "temp"),
            mock.patch.object(config, "VECTOR_INDEX_PATH", data_root / "data" / "vector_index.json"),
            mock.patch.object(config, "DB_PATH", data_root / "data" / "atlas.sqlite"),
            mock.patch.object(config, "MODELS_DIR", data_root / "models"),
        )
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)
        for folder in (config.DATA_DIR, config.DOCS_DIR, config.TEMP_DIR, config.MODELS_DIR):
            folder.mkdir(parents=True, exist_ok=True)

        self.token = "token-do-fluxo-de-teste"
        # NOTA: DatabaseManager/VectorStore capturam config.DB_PATH como valor
        # padrão na definição (def time); por isso os caminhos vão explícitos.
        assistant = AtlasAssistant.__new__(AtlasAssistant)
        assistant.db = DatabaseManager(data_root / "data" / "atlas.sqlite")
        assistant.vector_store = LocalVectorStore(data_root / "data" / "vector_index.json")
        assistant.versioning = VersioningManager(assistant.db, assistant.vector_store)
        assistant.retriever = HybridRetriever(assistant.db, assistant.vector_store)
        assistant.llm_engine = LocalLLMEngine()
        assistant.glossary = GlossaryManager(assistant.db)
        assistant.professions = ProfessionsManager(assistant.db)
        self.server = create_server(assistant, self.token, 0)
        self.port = self.server.server_port
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    # -- helpers HTTP -----------------------------------------------------
    def api(self, method, path, body=None, token=None, host=None):
        url = f"http://127.0.0.1:{self.port}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = urllib.request.Request(url, data=data, method=method)
        request.add_header("Host", host or f"127.0.0.1:{self.port}")
        request.add_header("X-Atlas-Token", token if token is not None else self.token)
        if body is not None:
            request.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read()
                try:
                    return response.status, json.loads(raw.decode("utf-8"))
                except ValueError:
                    return response.status, raw
        except urllib.error.HTTPError as exc:
            status = exc.code
            body = exc.read().decode("utf-8", errors="replace")
            exc.close()
            return status, body

    # -- jornada completa -------------------------------------------------
    def test_jornada_completa_do_usuario(self):
        # 1. Dedo no pulso: /api/meta (versao + capacidades da pílula de modo).
        status, meta = self.api("GET", "/api/meta")
        self.assertEqual(status, 200)
        self.assertEqual(meta["app"], "Atlas")
        self.assertRegex(meta["version"], r"^\d+\.\d+\.\d+")
        self.assertFalse(meta["llm_available"])
        self.assertTrue(meta["pdf_available"])

        # 2. Biblioteca vazia (tela Documentos nova).
        status, catalog = self.api("GET", "/api/catalog?all=false")
        self.assertEqual(status, 200)
        self.assertEqual(catalog["catalog"], [])

        # 3. Botao "Carregar amostras".
        status, samples = self.api("POST", "/api/load-samples", {})
        self.assertEqual(status, 200)
        self.assertEqual(samples["status"], "samples_loaded")
        self.assertGreaterEqual(len(samples["results"]), 3)

        # 4. Biblioteca preenchida (tabela + filtro de Biblioteca).
        status, catalog = self.api("GET", "/api/catalog?all=false")
        names = {item["friendly_name"] for item in catalog["catalog"]}
        self.assertIn("Habitação SBPE", names)
        self.assertIn("Normativo Rendas", names)

        # 5. Atlas Search (topbar).
        status, search = self.api("GET", "/api/instant-search?q=renda")
        self.assertEqual(status, 200)
        self.assertTrue(search["primary_matches"] or search["snippet_matches"])

        # 6. Botao "Nova consulta".
        status, session = self.api("POST", "/api/new-session", {"title": "Teste"})
        self.assertEqual(status, 200)
        session_id = session["session_id"]

        # 7. Botao "Consultar" com historico.
        status, answer = self.api(
            "POST",
            "/api/query",
            {
                "question": "Qual o limite de comprometimento de renda?",
                "session_id": session_id,
                "save_history": True,
                "friendly_filter": None,
                "use_llm": False,
            },
        )
        self.assertEqual(status, 200)
        self.assertTrue(answer["final_decision"])
        self.assertIn("citations", answer)

        # 8. Clicar na conversa em Recentes (historico).
        status, messages = self.api(
            "GET", f"/api/chat-messages?session_id={session_id}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(messages["messages"]), 2)  # pergunta + resposta

        # 9. Auditoria registrou (sem tela, mas gravada).
        status, audit = self.api("GET", "/api/audit?limit=10")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(audit["logs"]), 1)

        # 10. Glossario (Ferramentas).
        status, glossary = self.api("GET", "/api/glossary")
        self.assertEqual(status, 200)
        self.assertIn("MN", glossary["glossary"])

        # 11. Formulario "Anexar documento" (Ferramentas).
        status, upload = self.api(
            "POST",
            "/api/upload-category",
            {
                "friendly_name": "Manual de Teste Zebra",
                "code": "MANUAL_ZEBRA",
                "title": "Manual de Teste Zebra",
                "version_label": "v2 · Março/2026",  # padrão da UI (já foi recusado)
                "effective_date": "2026-01-01",
                "content": TEST_MANUAL_CONTENT,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(upload["status"], "success")
        self.assertGreater(upload["total_chunks"], 0)

        # 12. Consultar o documento novo com filtro de Biblioteca.
        status, zebra = self.api(
            "POST",
            "/api/query",
            {
                "question": "Qual o limite do coeficiente ZEBRA?",
                "session_id": session_id,
                "save_history": True,
                "friendly_filter": "Manual de Teste Zebra",
                "use_llm": False,
            },
        )
        self.assertEqual(status, 200)
        self.assertTrue(zebra["is_grounded"])
        self.assertGreater(len(zebra["citations"]), 0)
        self.assertIn("42", zebra["final_decision"])

        # 13. Modo anonimo: nao persiste conversa nem auditoria.
        _, before_messages = self.api("GET", f"/api/chat-messages?session_id={session_id}")
        _, before_audit = self.api("GET", "/api/audit?limit=100")
        status, anon = self.api(
            "POST",
            "/api/query",
            {
                "question": "Pergunta anonima que nao deve ficar gravada",
                "session_id": session_id,
                "save_history": False,
            },
        )
        self.assertEqual(status, 200)
        _, after_messages = self.api("GET", f"/api/chat-messages?session_id={session_id}")
        _, after_audit = self.api("GET", "/api/audit?limit=100")
        self.assertEqual(len(after_messages["messages"]), len(before_messages["messages"]))
        self.assertEqual(len(after_audit["logs"]), len(before_audit["logs"]))

        # 14. Purge de amostras: remove amostras padrão e preserva o do usuário.
        status, purge = self.api("POST", "/api/purge-samples", {})
        self.assertEqual(status, 200)
        self.assertEqual(purge["status"], "samples_purged")
        self.assertGreaterEqual(purge["purged_count"], 3)
        status, catalog_after = self.api("GET", "/api/catalog?all=false")
        remaining_names = {item["friendly_name"] for item in catalog_after["catalog"]}
        self.assertIn("Manual de Teste Zebra", remaining_names)
        self.assertNotIn("Habitação SBPE", remaining_names)
        self.assertNotIn("Normativo Rendas", remaining_names)

        # 14. Excluir conversa (✕ em Recentes).
        status, _ = self.api("POST", "/api/delete-session", {"session_id": session_id})
        self.assertEqual(status, 200)
        _, sessions = self.api("GET", "/api/chat-sessions")
        self.assertEqual(sessions["sessions"], [])

        # 15. Seguranca: sem token -> 401; Host estranho -> 403.
        status, _ = self.api("GET", "/api/meta", token="errado")
        self.assertEqual(status, 401)
        status, _ = self.api("GET", "/api/meta", host="evil.example:80")
        self.assertEqual(status, 403)

        # 16. Arquivos estaticos da UI + traversal bloqueado.
        status, body = self.api("GET", "/", token="qualquer")
        self.assertEqual(status, 200)
        self.assertIn(b"<title>Atlas</title>", body)
        status, js = self.api("GET", "/js/app.js", token="qualquer")
        self.assertEqual(status, 200)
        self.assertIn(b"handleSendQuery", js)
        status, _ = self.api("GET", "/../config.py", token="qualquer")
        self.assertEqual(status, 403)

    def test_glossario_crud_completo(self):
        # Adicionar.
        status, added = self.api(
            "POST", "/api/glossary/add", {"term": "TST", "definition": "Termo de teste"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(added["term"], "TST")
        _, glossary = self.api("GET", "/api/glossary")
        self.assertEqual(glossary["glossary"]["TST"], "Termo de teste")
        # Duplicada rejeita.
        status, _ = self.api(
            "POST", "/api/glossary/add", {"term": "TST", "definition": "outra"}
        )
        self.assertEqual(status, 400)
        # Renomear + alterar.
        status, updated = self.api(
            "POST",
            "/api/glossary/update",
            {"term": "TST", "new_term": "TST2", "definition": "Termo dois"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["term"], "TST2")
        _, glossary = self.api("GET", "/api/glossary")
        self.assertNotIn("TST", glossary["glossary"])
        self.assertEqual(glossary["glossary"]["TST2"], "Termo dois")
        # Excluir + excluir de novo (404 logico = 400).
        status, _ = self.api("POST", "/api/glossary/delete", {"term": "TST2"})
        self.assertEqual(status, 200)
        status, _ = self.api("POST", "/api/glossary/delete", {"term": "TST2"})
        self.assertEqual(status, 400)

    def test_checklist_da_biblioteca_alimenta_o_mapa(self):
        texto = "Proponente | Ok\nIdentidade | ( ) Sim\nPacto | ( ) Sim, se aplicável\n( ) Não se aplica\n"
        status, _ = self.api("POST", "/api/upload-category",
                             {"friendly_name": "Checklist MCMV", "code": "CK_MCMV", "content": texto})
        self.assertEqual(status, 200)
        status, data = self.api("POST", "/api/checklists/link", {"program": "mcmv", "category": "Checklist MCMV"})
        self.assertEqual(status, 200)
        mcmv = next(p for p in data["programs"] if p["program"] == "mcmv")
        self.assertEqual(mcmv["total"], 2)
        self.assertEqual(mcmv["doc"]["code"], "CK_MCMV")
        # Nova versão da mesma categoria: o vínculo segue a categoria, sem novo passo.
        self.api("POST", "/api/upload-category",
                 {"friendly_name": "Checklist MCMV", "code": "CK_MCMV", "content": texto + "Renda | ( ) Sim\n"})
        status, data = self.api("GET", "/api/checklists")
        self.assertEqual(next(p for p in data["programs"] if p["program"] == "mcmv")["total"], 3)
        status, _ = self.api("POST", "/api/checklists/link", {"program": "xyz", "category": "Checklist MCMV"})
        self.assertEqual(status, 400)
        status, _ = self.api("POST", "/api/checklists/link", {"program": "egi", "category": "Nao existe"})
        self.assertEqual(status, 400)

    def test_upload_de_arquivo_real(self):
        import base64

        raw = base64.b64encode("Regra do anexo binario 77%: aprovar.".encode("utf-8")).decode()
        status, upload = self.api(
            "POST",
            "/api/upload-category",
            {
                "friendly_name": "Anexo Real",
                "code": "ANEXO_REAL",
                "filename": "memorando.txt",
                "content_b64": raw,
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(upload["status"], "success")
        # O arquivo original é servido com o conteúdo (antes só ia o cabeçalho).
        status, body = self.api("GET", "/api/document-file?doc_code=ANEXO_REAL")
        self.assertEqual(status, 200)
        self.assertIn(b"Regra do anexo binario 77%", body)
        with mock.patch("os.startfile", create=True) as startfile:
            status, opened = self.api("POST", "/api/open-document-file", {"doc_code": "ANEXO_REAL"})
        self.assertEqual((status, opened), (200, {"status": "opened"}))
        self.assertTrue(startfile.call_args[0][0].endswith(".txt"))
        status, _ = self.api("POST", "/api/open-document-file", {"doc_code": "NAO_EXISTE"})
        self.assertEqual(status, 404)
        # Extensao proibida.
        status, _ = self.api(
            "POST",
            "/api/upload-category",
            {
                "friendly_name": "Anexo Ruim",
                "code": "ANEXO_RUIM",
                "filename": "virus.exe",
                "content_b64": raw,
            },
        )
        self.assertEqual(status, 400)
        # Base64 invalido.
        status, _ = self.api(
            "POST",
            "/api/upload-category",
            {
                "friendly_name": "Anexo Ruim",
                "code": "ANEXO_RUIM",
                "filename": "doc.txt",
                "content_b64": "!!!nao-e-base64!!!",
            },
        )
        self.assertEqual(status, 400)

    def test_consulta_vazia_nunca_salva(self):
        _, before_audit = self.api("GET", "/api/audit?limit=100")
        status, _ = self.api("POST", "/api/query", {"question": "   "})
        self.assertEqual(status, 400)
        _, after_audit = self.api("GET", "/api/audit?limit=100")
        self.assertEqual(len(after_audit["logs"]), len(before_audit["logs"]))

    def test_visualizador_e_exclusao_de_documento(self):
        status, upload = self.api(
            "POST",
            "/api/upload-category",
            {
                "friendly_name": "Doc Viewer",
                "code": "DOC_VIEWER",
                "content": "Conteúdo do documento para visualização interna.",
            },
        )
        self.assertEqual(status, 200)
        # Viewer: documento + trechos.
        status, viewer = self.api("GET", "/api/document?doc_code=DOC_VIEWER")
        self.assertEqual(status, 200)
        self.assertEqual(viewer["document"]["code"], "DOC_VIEWER")
        self.assertGreater(len(viewer["chunks"]), 0)
        self.assertIn("chunk_id", viewer["chunks"][0])
        # Código inexistente.
        status, _ = self.api("GET", "/api/document?doc_code=INEXISTENTE")
        self.assertEqual(status, 400)
        # Excluir documento some do catálogo.
        doc_id = upload["doc_id"]
        status, _ = self.api("POST", "/api/delete-document", {"doc_id": doc_id})
        self.assertEqual(status, 200)
        _, catalog = self.api("GET", "/api/catalog?all=false")
        self.assertNotIn(doc_id, [d["doc_id"] for d in catalog["catalog"]])
        status, _ = self.api("POST", "/api/delete-document", {})
        self.assertEqual(status, 400)

    def test_upload_com_notas_e_palavras_chave(self):
        status, upload = self.api(
            "POST",
            "/api/upload-category",
            {
                "friendly_name": "Doc Com Notas",
                "code": "DOC_NOTAS",
                "content": "Texto base do documento com notas.",
                "notes": "Observação do usuário sobre origem",
                "keywords": "origem, teste",
            },
        )
        self.assertEqual(status, 200)
        self.assertGreater(upload["total_chunks"], 0)
        status, viewer = self.api("GET", "/api/document?doc_code=DOC_NOTAS")
        sections = [c["section_title"] for c in viewer["chunks"]]
        self.assertIn("Observações do usuário", sections)

    def test_abrir_pagina_de_modelos(self):
        # Nunca abrir o navegador de verdade nem acessar o Hugging Face nos testes.
        with mock.patch("webbrowser.open") as opener:
            status, data = self.api("POST", "/api/open-models-page", {})
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "opened")
        opener.assert_called_once()
        self.assertIn("huggingface.co", opener.call_args.args[0])

    def test_atualizador_informa_indisponibilidade_em_build_de_desenvolvimento(self):
        status, data = self.api("GET", "/api/updates")
        self.assertEqual(status, 200)
        self.assertFalse(data["supported"])
        self.assertEqual(data["state"], "unsupported")

        status, error = self.api("POST", "/api/updates/check", {})
        self.assertEqual(status, 409)
        self.assertIn("não estão disponíveis", error)

        manager = mock.Mock()
        manager.check_now.return_value = {"state": "checking", "supported": True}
        self.server.update_manager = manager
        status, data = self.api("POST", "/api/updates/check", {})
        self.assertEqual(status, 200)
        self.assertEqual(data["state"], "checking")
        manager.check_now.assert_called_once_with()

    def test_abrir_pasta_de_modelos(self):
        import os
        from unittest import mock as _mock

        with _mock.patch.object(os, "startfile", create=True) as opener:
            status, data = self.api("POST", "/api/open-models-folder", {})
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "opened")
        self.assertTrue(opener.called)
        self.assertIn("models", data["path"])

    def test_seletor_de_profissoes(self):
        # Lista começa vazia; sugerir sem lista rejeita.
        _, empty = self.api("GET", "/api/professions")
        self.assertEqual(empty["professions"], [])
        status, _ = self.api("POST", "/api/professions/match", {"description": "x"})
        self.assertEqual(status, 400)
        # Adicionar formal + informal.
        status, formal = self.api(
            "POST", "/api/professions/add",
            {"name": "Pedreiro de teste", "category": "informal",
             "keywords": "alvenaria construção casas"},
        )
        self.assertEqual(status, 200)
        status, other = self.api(
            "POST", "/api/professions/add",
            {"name": "Contador de teste", "category": "formal",
             "keywords": "contabilidade impostos"},
        )
        self.assertEqual(status, 200)
        # Categoria inválida e duplicada rejeitam.
        status, _ = self.api(
            "POST", "/api/professions/add",
            {"name": "Outro", "category": "alien"},
        )
        self.assertEqual(status, 400)
        status, _ = self.api(
            "POST", "/api/professions/add",
            {"name": "Pedreiro de teste", "category": "informal"},
        )
        self.assertEqual(status, 400)
        # Sugestão acerta a mais próxima.
        status, match = self.api(
            "POST", "/api/professions/match",
            {"description": "trabalha com alvenaria e construção de casas"},
        )
        self.assertEqual(status, 200)
        top = match["suggestions"][0]
        self.assertEqual(top["name"], "Pedreiro de teste")
        self.assertGreater(top["score"], 0)
        # Renomear + excluir.
        status, _ = self.api(
            "POST", "/api/professions/update",
            {"prof_id": formal["prof_id"], "name": "Pedreiro de teste",
             "keywords": "alvenaria"},
        )
        self.assertEqual(status, 200)
        status, _ = self.api(
            "POST", "/api/professions/delete", {"prof_id": other["prof_id"]}
        )
        self.assertEqual(status, 200)
        _, final = self.api("GET", "/api/professions")
        self.assertEqual(len(final["professions"]), 1)

    def test_ocupacoes_filtro_e_restaurar(self):
        self.api("POST", "/api/professions/add",
                 {"name": "Teste Formal", "category": "formal"})
        self.api("POST", "/api/professions/add",
                 {"name": "Teste Informal", "category": "informal"})
        # Filtro por categoria no match.
        status, match = self.api(
            "POST", "/api/professions/match",
            {"description": "teste", "category": "formal"},
        )
        self.assertEqual(status, 200)
        self.assertTrue(all(s["category"] == "formal" for s in match["suggestions"]))
        # Restaurar apaga as do usuário e repõe as oficiais do seed real.
        status, restored = self.api("POST", "/api/professions/restore", {})
        self.assertEqual(status, 200)
        self.assertEqual(restored["removed_user"], 2)
        self.assertGreater(restored["restored_official"], 300)
        _, final = self.api("GET", "/api/professions")
        names = [p["name"] for p in final["professions"]]
        self.assertNotIn("Teste Formal", names)
        self.assertNotIn("Teste Informal", names)
        self.assertTrue(all(p["source"] == "official" for p in final["professions"]))

    def test_seed_e_sinonimos_de_profissoes(self):
        import json
        import tempfile
        from pathlib import Path as _Path

        from core.crud import ProfessionsManager
        from core.database import DatabaseManager

        with tempfile.TemporaryDirectory() as tmp:
            db = DatabaseManager(_Path(tmp) / "seed.sqlite")
            manager = ProfessionsManager(db)
            seed = _Path(tmp) / "professions.json"
            seed.write_text(json.dumps({
                "formal": [{"code": "511", "name": "CABELEIREIRO BARBEIRO",
                            "synonyms": ["CABELEIREIRO", "BARBEIRO"]}],
                "informal": [{"code": "1", "name": "PEDREIRO", "synonyms": ["PEDREIRO"]}],
            }), encoding="utf-8")
            # Popula uma vez e nunca sobrescreve lista editada.
            self.assertEqual(manager.ensure_seeded(seed), 2)
            self.assertEqual(manager.ensure_seeded(seed), 0)
            self.assertEqual(len(manager.list()), 2)
            # Sinônimo resolve nome que não bate literal.
            top = manager.match("cabeleireira")[0]
            self.assertIn("CABELEIREIRO", top["name"])
            # Seed inexistente não quebra.
            self.assertEqual(
                manager.ensure_seeded(_Path(tmp) / "ausente.json"), 0
            )

    def test_normalizador_de_matricula(self):
        status, data = self.api(
            "POST", "/api/tools/normalize-matricula", {"text": "  abc-123!@# xyz  "}
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["normalized"], "abc-123! xyz")
        self.assertIn("@", data["removed_chars"])
        self.assertEqual(data["removed_count"], 2)
        # Transliteração sem forçar maiúscula, pontuação padrão preservada.
        status, data = self.api(
            "POST", "/api/tools/normalize-matricula",
            {"text": "São Paulo Nº 42º, Av. Brasil 100."},
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["normalized"], "Sao Paulo NO 42O, Av. Brasil 100")
        self.assertEqual(data["changed_count"], 3)
        self.assertEqual(data["removed_count"], 1)
        self.assertEqual(data["removed_chars"], ["."])
        status, data = self.api(
            "POST", "/api/tools/normalize-matricula", {"text": "@@ABC."}
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["normalized"], "ABC")
        self.assertEqual(data["removed_count"], 3)
        self.assertEqual(data["removed_chars"], [".", "@"])
        status, _ = self.api("POST", "/api/tools/normalize-matricula", {"text": "@@@"})
        self.assertEqual(status, 400)

    def test_organize_matricula_sem_modelo(self):
        status, data = self.api(
            "POST", "/api/tools/organize-matricula", {"text": "matricula 123"}
        )
        self.assertEqual(status, 400)
        self.assertIn("Modelo local ausente", data)

    def test_sessoes_vazias_sao_podadas(self):
        status, session = self.api("POST", "/api/new-session", {"title": "Vazia"})
        self.assertEqual(status, 200)
        # Listar já poda: sessão sem mensagens some.
        _, sessions = self.api("GET", "/api/chat-sessions")
        self.assertEqual(sessions["sessions"], [])
        # Endpoint explícito confirma.
        status, pruned = self.api("POST", "/api/prune-sessions", {})
        self.assertEqual(status, 200)
        self.assertIn("removed", pruned)


class UiContractTests(unittest.TestCase):
    """Todo getElementById usado no app.js precisa existir no index.html."""

    def test_home_inicia_no_hub_e_cards_apontam_para_areas_existentes(self):
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('data-current-view="home-view"', html)
        self.assertRegex(
            html,
            r'<section id="home-view" class="view-pane active" aria-label="Início">',
        )
        self.assertEqual(len(re.findall(r'class="view-pane active"', html)), 1)
        nav_tabs = set(re.findall(r'class="nav-tab(?: active)?" data-tab="([^"]+)"', html))
        destinations = set(re.findall(r'data-tab-target="([^"]+)"', html))
        self.assertTrue(destinations)
        self.assertTrue(destinations <= nav_tabs)
        self.assertIn("search-view", destinations)
        self.assertIn("matricula-view", destinations)

    def test_ids_da_ui_batem_com_o_js(self):
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "ui" / "js" / "app.js").read_text(encoding="utf-8")
        used_ids = set(re.findall(r'getElementById\("([^"]+)"\)', js))
        dynamic_ids = set(re.findall(r'\.id\s*=\s*"([^"]+)"', js))
        self.assertGreater(len(used_ids), 20)  # garante que a varredura é real
        missing = sorted(i for i in used_ids - dynamic_ids if f'id="{i}"' not in html)
        self.assertEqual(missing, [], f"IDs usados no JS e ausentes no HTML: {missing}")

    def test_sem_handlers_inline_no_html(self):
        html = (ROOT / "ui" / "index.html").read_text(encoding="utf-8")
        inline = re.findall(r'\son(click|change|input|submit|keydown|keyup)=', html)
        self.assertEqual(inline, [])


if __name__ == "__main__":
    unittest.main()
