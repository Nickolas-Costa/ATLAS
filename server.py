"""
Servidor Local de API e Interface do Atlas (100% Offline & Localhost, local-first)
"""

import json
import os
import sys
import mimetypes
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from pathlib import Path

import config
from rag.assistant import AtlasAssistant

def get_version() -> str:
    try:
        return (Path(__file__).resolve().parent / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


assistant = AtlasAssistant()

class AtlasRequestHandler(BaseHTTPRequestHandler):
    def _set_cors_and_headers(self, status=200, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self):
        self._set_cors_and_headers(200)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        # 0. Metadados do app (nome + versão SemVer de VERSION)
        if path == "/api/meta":
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps(
                {"app": "Atlas", "version": get_version()}, ensure_ascii=False
            ).encode("utf-8"))
            return

        # 1. Catálogo de Normativos
        if path == "/api/catalog":
            include_superseded = params.get("all", ["false"])[0].lower() == "true"
            catalog = assistant.get_catalog(include_superseded=include_superseded)
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"catalog": catalog}, ensure_ascii=False).encode("utf-8"))
            return

        # 2. Atlas Search (busca instantânea local)
        elif path == "/api/instant-search":
            q = params.get("q", [""])[0]
            search_res = assistant.instant_search(q)
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps(search_res, ensure_ascii=False).encode("utf-8"))
            return

        # 3. Sessões de Chat (Histórico Estilo ChatGPT)
        elif path == "/api/chat-sessions":
            sessions = assistant.list_chat_sessions()
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"sessions": sessions}, ensure_ascii=False).encode("utf-8"))
            return

        elif path == "/api/chat-messages":
            s_id = params.get("session_id", [""])[0]
            messages = assistant.get_chat_session_messages(s_id)
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"messages": messages}, ensure_ascii=False).encode("utf-8"))
            return

        # 4. Auditoria e Logs
        elif path == "/api/audit":
            limit = int(params.get("limit", [50])[0])
            logs = assistant.get_audit_trail(limit=limit)
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"logs": logs}, ensure_ascii=False).encode("utf-8"))
            return

        # 5. Glossário operacional
        elif path == "/api/glossary":
            glossary = assistant.get_glossary_terms()
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"glossary": glossary}, ensure_ascii=False).encode("utf-8"))
            return

        # 6. Carregar Amostras Iniciais (incluindo RTF e Pacote ZIP MO 43000)
        elif path == "/api/load-samples":
            results = []
            f_mo = config.SAMPLE_DATA_DIR / "MO_43000_Imobiliario_PF.zip"
            if f_mo.exists():
                r_zip = assistant.ingest_by_category(f_mo, friendly_name="MO 43000 - Imobiliário PF", custom_code="MO_43000", custom_title="Manual Geral Imobiliário PF (Pacote ZIP com Formulários)")
                results.append(r_zip)

            f_rendas = config.SAMPLE_DATA_DIR / "Normativo_Rendas_v1.rtf"
            if f_rendas.exists():
                r = assistant.ingest_by_category(f_rendas, friendly_name="Normativo Rendas", custom_code="MN_RENDAS_002")
                results.append(r)

            f_consig = config.SAMPLE_DATA_DIR / "Normativo_Consignado_v1.rtf"
            if f_consig.exists():
                r = assistant.ingest_by_category(f_consig, friendly_name="Normativo Consignado", custom_code="CO_CONSIGNADO_010")
                results.append(r)

            f_hab = config.SAMPLE_DATA_DIR / "MN_HAB_001_v1_Fev2026.txt"
            if f_hab.exists():
                r = assistant.ingest_by_category(f_hab, friendly_name="Habitação SBPE", custom_code="MN_HAB_001")
                results.append(r)

            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"status": "samples_loaded", "results": results}, ensure_ascii=False).encode("utf-8"))
            return

        # Servir Arquivos Estáticos da UI
        if path == "/" or path == "":
            path = "/index.html"

        file_path = config.UI_DIR / path.lstrip("/")
        if file_path.exists() and file_path.is_file():
            mime_type, _ = mimetypes.guess_type(str(file_path))
            mime_type = mime_type or "application/octet-stream"
            self._set_cors_and_headers(200, mime_type)
            with open(file_path, "rb") as f:
                self.wfile.write(f.read())
        else:
            self._set_cors_and_headers(404, "text/plain")
            self.wfile.write(b"404 Not Found")

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length).decode("utf-8") if content_length > 0 else "{}"

        try:
            payload = json.loads(body)
        except Exception:
            payload = {}

        if path == "/api/query":
            question = payload.get("question", "").strip()
            session_id = payload.get("session_id")
            save_history = payload.get("save_history", True)
            friendly_filter = payload.get("friendly_filter")

            if not question:
                self._set_cors_and_headers(400)
                self.wfile.write(json.dumps({"error": "Pergunta vazia"}).encode("utf-8"))
                return

            use_llm = payload.get("use_llm", False)

            response = assistant.ask(
                question=question,
                session_id=session_id,
                save_history=save_history,
                friendly_filter=friendly_filter,
                use_llm=use_llm
            )
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps(response.to_dict(), ensure_ascii=False).encode("utf-8"))
            return

        elif path == "/api/new-session":
            title = payload.get("title", "Nova Consulta")
            s_id = assistant.create_new_chat_session(title=title)
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"session_id": s_id}, ensure_ascii=False).encode("utf-8"))
            return

        elif path == "/api/delete-session":
            s_id = payload.get("session_id")
            if s_id:
                assistant.delete_chat_session(s_id)
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps({"status": "deleted"}, ensure_ascii=False).encode("utf-8"))
            return

        elif path == "/api/upload-category":
            friendly_name = payload.get("friendly_name", "Normativo Geral").strip()
            code = payload.get("code", "NORMATIVO_ATLAS").strip()
            title = payload.get("title", friendly_name).strip()
            version_label = payload.get("version_label", "v1").strip()
            effective_date = payload.get("effective_date", "2026-03-01").strip()
            content = payload.get("content", "").strip()

            temp_file = config.DATA_DIR / f"{friendly_name.replace(' ', '_')}.rtf"
            with open(temp_file, "w", encoding="utf-8") as f:
                f.write(content)

            res = assistant.ingest_by_category(
                file_path=temp_file,
                friendly_name=friendly_name,
                custom_code=code,
                custom_title=title,
                custom_version_label=version_label,
                custom_effective_date=effective_date
            )
            self._set_cors_and_headers(200)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return

        self._set_cors_and_headers(404)
        self.wfile.write(json.dumps({"error": "Endpoint não encontrado"}).encode("utf-8"))

def run_server(port=config.SERVER_PORT):
    server_address = (config.SERVER_HOST, port)
    httpd = HTTPServer(server_address, AtlasRequestHandler)
    print(f"\n=======================================================")
    print(f"  ATLAS (100% OFFLINE, local-first)")
    print(f"  Ambiente Local Seguro: http://{config.SERVER_HOST}:{port}")
    print(f"  Sem conexões externas.")
    print(f"=======================================================\n")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor finalizado com sucesso.")

if __name__ == "__main__":
    run_server()
