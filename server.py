"""Servidor HTTP local do Atlas."""

import json
import mimetypes
import os
import re
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional, Dict, Any
from urllib.parse import parse_qs, urlparse

import config
from core.converter import DocumentConverter
from core.jobguard import JobAborted, guard
from rag.assistant import AtlasAssistant

UPLOAD_JOBS: Dict[str, Dict[str, Any]] = {}
JOBS_LOCK = threading.Lock()
# Uma ingestão por vez: duas em paralelo disputariam o índice vetorial e a CPU.
INGEST_LOCK = threading.Lock()
FINISHED_JOB_TTL_SECONDS = 600


def _updates_unsupported_message() -> str:
    """Diz por que não há atualizador: cópia fora da instalação (ex.: dist/ do build) ou modo dev."""
    if getattr(sys, "frozen", False):
        return ("Esta cópia do Atlas não é a instalada (" + str(Path(sys.executable).parent) + "). "
                "Para receber atualizações, abra o Atlas pelo menu Iniciar.")
    return "Atualizações não se aplicam ao modo de desenvolvimento."


class IngestBusyError(Exception):
    """Já existe um documento em processamento."""

class UploadJobManager:
    @staticmethod
    def create_job() -> str:
        job_id = f"job_{uuid.uuid4().hex[:10]}"
        now = time.monotonic()
        with JOBS_LOCK:
            # Jobs encerrados ficam só o suficiente para a interface ler o resultado.
            for old_id in [
                jid for jid, job in UPLOAD_JOBS.items()
                if job["status"] != "processing" and now - job["_heartbeat"] > FINISHED_JOB_TTL_SECONDS
            ]:
                del UPLOAD_JOBS[old_id]
            UPLOAD_JOBS[job_id] = {
                "job_id": job_id,
                "percent": 5,
                "message": "Iniciando processamento...",
                "status": "processing",
                "result": None,
                "error": None,
                "_heartbeat": now,
            }
        return job_id

    @staticmethod
    def update_job(job_id: str, percent: int, message: str):
        with JOBS_LOCK:
            if job_id in UPLOAD_JOBS:
                UPLOAD_JOBS[job_id]["percent"] = percent
                UPLOAD_JOBS[job_id]["message"] = message
                UPLOAD_JOBS[job_id]["_heartbeat"] = time.monotonic()

    @staticmethod
    def heartbeat(job_id: str) -> Optional[str]:
        """Sinal de vida da tarefa; devolve o motivo se ela deve parar."""
        with JOBS_LOCK:
            job = UPLOAD_JOBS.get(job_id)
            if job is None:
                return "Processamento descartado"
            if job["status"] != "processing":
                return job.get("error") or "Processamento interrompido"
            job["_heartbeat"] = time.monotonic()
            return None

    @staticmethod
    def _expire_if_idle(job: dict) -> None:
        # Chamado com JOBS_LOCK. A thread presa não pode ser morta, mas a
        # interface é liberada e a tarefa para no próximo checkpoint.
        if job["status"] == "processing" and time.monotonic() - job["_heartbeat"] > config.INGEST_IDLE_SECONDS:
            error = (
                f"O processamento parou de responder por mais de {config.INGEST_IDLE_SECONDS}s "
                "e foi encerrado. Tente salvar o arquivo como .docx ou .pdf."
            )
            job.update(percent=100, status="failed", error=error, message=f"Erro: {error}")

    @staticmethod
    def complete_job(job_id: str, result: dict):
        with JOBS_LOCK:
            if job_id in UPLOAD_JOBS:
                UPLOAD_JOBS[job_id]["_heartbeat"] = time.monotonic()
                UPLOAD_JOBS[job_id]["percent"] = 100
                UPLOAD_JOBS[job_id]["message"] = "Concluído com sucesso!"
                UPLOAD_JOBS[job_id]["status"] = "completed"
                UPLOAD_JOBS[job_id]["result"] = result

    @staticmethod
    def fail_job(job_id: str, error_msg: str):
        with JOBS_LOCK:
            if job_id in UPLOAD_JOBS and UPLOAD_JOBS[job_id]["status"] == "processing":
                UPLOAD_JOBS[job_id]["_heartbeat"] = time.monotonic()
                UPLOAD_JOBS[job_id]["percent"] = 100
                UPLOAD_JOBS[job_id]["message"] = f"Erro: {error_msg}"
                UPLOAD_JOBS[job_id]["status"] = "failed"
                UPLOAD_JOBS[job_id]["error"] = error_msg

    @staticmethod
    def cancel_job(job_id: str):
        with JOBS_LOCK:
            if job_id in UPLOAD_JOBS:
                UPLOAD_JOBS[job_id]["status"] = "cancelled"
                UPLOAD_JOBS[job_id]["error"] = "Processamento cancelado pelo usuário"
                UPLOAD_JOBS[job_id]["message"] = "Processamento cancelado pelo usuário"

    @staticmethod
    def is_cancelled(job_id: str) -> bool:
        with JOBS_LOCK:
            job = UPLOAD_JOBS.get(job_id)
            return job is not None and job.get("status") == "cancelled"

    @staticmethod
    def get_job(job_id: str) -> Optional[dict]:
        with JOBS_LOCK:
            job = UPLOAD_JOBS.get(job_id)
            if job is None:
                return None
            UploadJobManager._expire_if_idle(job)
            return {k: v for k, v in job.items() if not k.startswith("_")}


def get_version() -> str:
    try:
        return config.VERSION_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return "0.0.0"


class AtlasHTTPServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, assistant: AtlasAssistant, token: str, update_manager=None):
        super().__init__(address, AtlasRequestHandler)
        self.assistant = assistant
        self.api_token = token
        self.update_manager = update_manager


class AtlasRequestHandler(BaseHTTPRequestHandler):
    server_version = "Atlas"

    @property
    def assistant(self) -> AtlasAssistant:
        return self.server.assistant

    def log_message(self, format, *args):
        return

    def _headers(self, status=200, content_type="application/json; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'self'; base-uri 'none'",
        )
        self.end_headers()

    def _json(self, payload, status=200):
        self._headers(status)
        self.wfile.write(json.dumps(payload, ensure_ascii=False).encode("utf-8"))

    def _valid_host(self):
        host = self.headers.get("Host", "").lower()
        port = self.server.server_port
        return host in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def _authorized(self, params=None):
        header_token = self.headers.get("X-Atlas-Token", "")
        if header_token == self.server.api_token:
            return True
        if params and isinstance(params, dict):
            url_token = params.get("token", [""])[0]
            if url_token and url_token == self.server.api_token:
                return True
        return False

    def _guard_api(self, params=None):
        if not self._valid_host():
            self._json({"error": "Host inválido"}, 403)
            return False
        if not self._authorized(params):
            self._json({"error": "Acesso não autorizado"}, 401)
            return False
        return True

    def _read_json(self):
        raw_length = self.headers.get("Content-Length", "0")
        try:
            content_length = int(raw_length)
        except ValueError as exc:
            raise ValueError("Content-Length inválido") from exc
        if content_length < 0 or content_length > config.MAX_REQUEST_BYTES:
            raise OverflowError("Payload excede o limite permitido")
        try:
            body = self.rfile.read(content_length).decode("utf-8") if content_length else "{}"
            payload = json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("JSON inválido") from exc
        if not isinstance(payload, dict):
            raise ValueError("O payload deve ser um objeto JSON")
        return payload

    def do_OPTIONS(self):
        self._json({"error": "Método não permitido"}, 405)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path.startswith("/api/"):
            params = parse_qs(parsed.query)
            if not self._guard_api(params):
                return
            try:
                self._dispatch_get_api(parsed.path, params)
            except (ValueError, TypeError) as exc:
                self._json({"error": str(exc)}, 400)
            except Exception:
                self._json({"error": "Falha interna ao processar a solicitação"}, 500)
            return
        self._serve_static(parsed.path)

    def _dispatch_get_api(self, path, params):
        if path.startswith("/api/mapa/"):
            from mapa import api as mapa_api

            mapa_api.handle_get(self, path, params)
        elif path == "/api/updates":
            manager = self.server.update_manager
            if manager:
                self._json(manager.get_status())
            else:
                self._json({
                    "state": "unsupported",
                    "message": _updates_unsupported_message(),
                    "supported": False,
                    "busy": False,
                    "pending": False,
                    "auto_update": False,
                    "current_version": get_version(),
                })
        elif path == "/api/meta":
            import importlib.util

            gguf_name = None
            try:
                ggufs = config.get_gguf_models()
                gguf_name = ggufs[0].name if ggufs else None
            except OSError:
                gguf_name = None
            llm_avail = False
            try:
                llm_avail = self.assistant.llm_engine.is_available()
            except Exception:
                llm_avail = False
            self._json(
                {
                    "app": "Atlas",
                    "version": get_version(),
                    "llm_available": llm_avail,
                    "llm_model": gguf_name,
                    "models_dir": str(config.MODELS_DIR),
                    "pdf_available": importlib.util.find_spec("pypdf") is not None,
                }
            )
        elif path == "/api/catalog":
            include_all = params.get("all", ["false"])[0].lower() == "true"
            self._json({"catalog": self.assistant.get_catalog(include_superseded=include_all)})
        elif path == "/api/instant-search":
            self._json(self.assistant.instant_search(params.get("q", [""])[0][:500]))
        elif path == "/api/chat-sessions":
            self._json({"sessions": self.assistant.list_chat_sessions()})
        elif path == "/api/chat-messages":
            self._json({"messages": self.assistant.get_chat_session_messages(params.get("session_id", [""])[0])})
        elif path == "/api/audit":
            limit = max(1, min(500, int(params.get("limit", [50])[0])))
            self._json({"logs": self.assistant.get_audit_trail(limit=limit)})
        elif path == "/api/glossary":
            self._json({"glossary": self.assistant.get_glossary_terms()})
        elif path == "/api/professions":
            self._json({"professions": self.assistant.list_professions()})
        elif path == "/api/document":
            code = params.get("doc_code", [""])[0][:120]
            self._json(self.assistant.get_document_with_chunks(code))
        elif path == "/api/document-file":
            file_path = self._document_file(params.get("doc_code", [""])[0])
            if file_path is None:
                return
            mime_type = mimetypes.guess_type(str(file_path))[0] or "application/octet-stream"
            data = file_path.read_bytes()  # limitado por MAX_UPLOAD_BYTES na ingestão
            self.send_response(200)
            self.send_header("Content-Type", mime_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        elif path == "/api/checklists":
            from mapa import checklists

            self._json({"programs": checklists.list_checklists(self.assistant.db)})
        elif path == "/api/upload-progress":
            job_id = params.get("job_id", [""])[0]
            job = UploadJobManager.get_job(job_id)
            if not job:
                self._json({"error": "Job não encontrado"}, 404)
            else:
                self._json(job)
        else:
            self._json({"error": "Endpoint não encontrado"}, 404)

    def _serve_static(self, request_path):
        if not self._valid_host():
            self._json({"error": "Host inválido"}, 403)
            return
        relative = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
        root = config.UI_DIR.resolve()
        try:
            candidate = (root / relative).resolve()
            candidate.relative_to(root)
        except (OSError, ValueError):
            self._json({"error": "Caminho inválido"}, 403)
            return
        if not candidate.is_file():
            self._headers(404, "text/plain; charset=utf-8")
            self.wfile.write(b"404 Not Found")
            return
        mime_type = mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        self._headers(200, mime_type)
        self.wfile.write(candidate.read_bytes())

    def do_POST(self):
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            self._json({"error": "Endpoint não encontrado"}, 404)
            return
        if not self._guard_api():
            return
        try:
            payload = self._read_json()
            self._dispatch_post_api(parsed.path, payload)
        except OverflowError as exc:
            self._json({"error": str(exc)}, 413)
        except IngestBusyError as exc:
            self._json({"error": str(exc)}, 409)
        except JobAborted as exc:
            self._json({"error": str(exc)}, 408)
        except (ValueError, TypeError) as exc:
            self._json({"error": str(exc)}, 400)
        except Exception:
            self._json({"error": "Falha interna ao processar a solicitação"}, 500)

    def _dispatch_post_api(self, path, payload):
        if path.startswith("/api/mapa/"):
            from mapa import api as mapa_api

            mapa_api.handle_post(self, path, payload)
        elif path.startswith("/api/updates/"):
            manager = self.server.update_manager
            if not manager:
                self._json({"error": "Atualizações não estão disponíveis nesta instalação."}, 409)
            elif path == "/api/updates/check":
                self._json(manager.check_now())
            elif path == "/api/updates/preferences":
                self._json(manager.set_auto_update(payload.get("auto_update")))
            elif path == "/api/updates/download":
                self._json(manager.download_pending())
            elif path == "/api/updates/cancel":
                self._json(manager.cancel_pending())
            elif path == "/api/updates/install-now":
                self._json(manager.install_now())
            else:
                self._json({"error": "Endpoint não encontrado"}, 404)
        elif path == "/api/query":
            question = str(payload.get("question", "")).strip()
            if not question:
                raise ValueError("Pergunta vazia")
            if len(question) > 10_000:
                raise ValueError("Pergunta excede o limite permitido")
            response = self.assistant.ask(
                question=question,
                session_id=payload.get("session_id"),
                save_history=payload.get("save_history", True) is True,
                friendly_filter=payload.get("friendly_filter"),
                use_llm=payload.get("use_llm", False) is True,
            )
            self._json(response.to_dict())
        elif path == "/api/new-session":
            title = str(payload.get("title", "Nova Consulta")).strip()[:200] or "Nova Consulta"
            self._json({"session_id": self.assistant.create_new_chat_session(title=title)})
        elif path == "/api/delete-session":
            session_id = str(payload.get("session_id", "")).strip()
            if not session_id:
                raise ValueError("session_id obrigatório")
            self.assistant.delete_chat_session(session_id)
            self._json({"status": "deleted"})
        elif path == "/api/delete-document":
            doc_id = str(payload.get("doc_id", "")).strip()
            if not doc_id:
                raise ValueError("doc_id obrigatório")
            self.assistant.delete_document(doc_id)
            self._json({"status": "deleted"})
        elif path == "/api/purge-samples":
            res = self.assistant.purge_sample_documents()
            self._json(res)
        elif path == "/api/open-models-page":
            import webbrowser

            # URL fixa e allowlistada: nenhum input do usuário chega aqui.
            webbrowser.open(
                "https://huggingface.co/models?pipeline_tag=text-generation"
                "&library=gguf&sort=trending"
            )
            self._json({"status": "opened"})
        elif path == "/api/open-models-folder":
            # Caminho fixo do app: nenhum input do usuário chega aqui.
            config.MODELS_DIR.mkdir(parents=True, exist_ok=True)
            try:
                os.startfile(str(config.MODELS_DIR))  # noqa: S606 (Windows)
            except OSError as exc:
                raise ValueError(f"Não foi possível abrir a pasta: {exc}") from exc
            self._json({"status": "opened", "path": str(config.MODELS_DIR)})
        elif path == "/api/prune-sessions":
            removed = self.assistant.prune_empty_sessions()
            self._json({"status": "pruned", "removed": removed})
        elif path == "/api/delete-all-sessions":
            removed = self.assistant.delete_all_chat_sessions()
            self._json({"status": "deleted_all", "removed": removed})
        elif path == "/api/glossary/add":
            term = self.assistant.add_glossary_term(
                str(payload.get("term", "")),
                str(payload.get("definition", "")),
            )
            self._json({"status": "added", **term})
        elif path == "/api/glossary/update":
            term = self.assistant.update_glossary_term(
                str(payload.get("term", "")),
                str(payload.get("new_term", "")) or None,
                str(payload.get("definition", "")) if "definition" in payload else None,
            )
            self._json({"status": "updated", **term})
        elif path == "/api/glossary/delete":
            removed = self.assistant.delete_glossary_term(str(payload.get("term", "")))
            if not removed:
                raise ValueError("Sigla não encontrada")
            self._json({"status": "deleted"})
        elif path == "/api/professions/add":
            prof = self.assistant.add_profession(
                str(payload.get("name", "")),
                str(payload.get("category", "formal")),
                str(payload.get("keywords", "")),
                str(payload.get("code", "")),
                str(payload.get("synonyms", "")),
            )
            self._json({"status": "added", **prof})
        elif path == "/api/professions/update":
            prof = self.assistant.update_profession(
                payload.get("prof_id"),
                str(payload.get("name", "")) or None,
                str(payload.get("category", "")) or None,
                str(payload.get("keywords", "")) if "keywords" in payload else None,
                str(payload.get("code", "")) if "code" in payload else None,
                str(payload.get("synonyms", "")) if "synonyms" in payload else None,
            )
            self._json({"status": "updated", **prof})
        elif path == "/api/professions/delete":
            removed = self.assistant.delete_profession(payload.get("prof_id"))
            if not removed:
                raise ValueError("Profissão não encontrada")
            self._json({"status": "deleted"})
        elif path == "/api/professions/match":
            suggestions = self.assistant.match_profession(
                str(payload.get("description", "")), payload.get("top_k", 3),
                str(payload.get("category", "")) or None,
            )
            self._json({"suggestions": suggestions})
        elif path == "/api/professions/restore":
            self._json({"status": "restored", **self.assistant.restore_professions()})
        elif path == "/api/tools/normalize-matricula":
            self._json(self.assistant.normalize_matricula(str(payload.get("text", ""))))
        elif path == "/api/tools/organize-matricula":
            self._json(self.assistant.organize_matricula(str(payload.get("text", ""))))
        elif path == "/api/upload-category":
            self._upload_category(payload)
        elif path == "/api/cancel-upload":
            job_id = str(payload.get("job_id", "")).strip()
            if not job_id:
                raise ValueError("job_id obrigatório")
            UploadJobManager.cancel_job(job_id)
            self._json({"status": "cancelled", "job_id": job_id})
        elif path == "/api/checklists/link":
            from mapa import checklists

            program = str(payload.get("program", ""))
            self._json({"programs": checklists.link(self.assistant.db, program, payload.get("category"))})
        elif path == "/api/open-document-file":
            # Abre o arquivo original no aplicativo padrão do Windows (Word, leitor de PDF…).
            file_path = self._document_file(str(payload.get("doc_code", "")))
            if file_path is None:
                return
            try:
                os.startfile(str(file_path))  # noqa: S606 — caminho validado dentro de DOCS_DIR
            except (OSError, AttributeError) as exc:
                raise ValueError(f"Não foi possível abrir o arquivo: {exc}") from exc
            self._json({"status": "opened"})
        elif path == "/api/convert-document":
            self._convert_document(payload)
        elif path == "/api/load-samples":
            self._load_samples()
        else:
            self._json({"error": "Endpoint não encontrado"}, 404)

    def _document_file(self, code) -> Optional[Path]:
        """Caminho do arquivo original do documento, só dentro de DOCS_DIR; responde o erro e devolve None."""
        doc = self.assistant.db.get_document_by_code(str(code)[:120])
        if not doc or not doc.file_path:
            self._json({"error": "Documento não encontrado"}, 404)
            return None
        file_path = Path(doc.file_path).resolve()
        try:
            file_path.relative_to(config.DOCS_DIR.resolve())
        except (OSError, ValueError):
            self._json({"error": "Acesso não permitido"}, 403)
            return None
        if not file_path.is_file():
            self._json({"error": "Arquivo não encontrado no disco"}, 404)
            return None
        return file_path

    @staticmethod
    def _clean_metadata(value, field, limit=200):
        value = str(value or "").strip()
        if not value or len(value) > limit or not re.fullmatch(r"[\w .()\-À-ÿ]+", value):
            raise ValueError(f"{field} inválido")
        if any(sep in value for sep in ("/", "\\")):
            raise ValueError(f"{field} inválido")
        return value

    def _upload_category(self, payload):
        import base64
        import binascii

        friendly_name = self._clean_metadata(payload.get("friendly_name", "Normativo Geral"), "Nome")
        code = self._clean_metadata(payload.get("code", "NORMATIVO_ATLAS"), "Código", 80)
        title = self._clean_metadata(payload.get("title", friendly_name), "Título")
        # Rótulo só é exibido (nunca vira caminho): aceita "v2 · Março/2026".
        version_label = str(payload.get("version_label") or "v1").strip()
        if len(version_label) > 80 or re.search(r"[\x00-\x1f<>]", version_label):
            raise ValueError("Versão inválida")
        effective_date = str(payload.get("effective_date", "")).strip()
        if effective_date and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", effective_date):
            raise ValueError("Data de vigência inválida")

        content_b64 = payload.get("content_b64")
        if content_b64:
            filename = re.sub(r"[^A-Za-z0-9_.\-]", "_", str(payload.get("filename", "documento")))
            suffix = Path(filename).suffix.lower()
            if suffix not in config.UPLOAD_ALLOWED_EXTS:
                raise ValueError("Tipo de arquivo não suportado")
            try:
                raw = base64.b64decode(content_b64, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError("Arquivo inválido (base64)") from exc
            if not raw or len(raw) > config.MAX_UPLOAD_BYTES:
                raise ValueError("Arquivo vazio ou acima do limite permitido")
            data, is_binary, out_suffix = raw, True, suffix
        else:
            content = str(payload.get("content", "")).strip()
            if not content:
                raise ValueError("Conteúdo vazio")
            data, is_binary, out_suffix = content, False, ".txt"

        if not INGEST_LOCK.acquire(blocking=False):
            raise IngestBusyError(
                "Já existe um documento em processamento. Aguarde terminar para enviar o próximo."
            )
        job_id = UploadJobManager.create_job()
        assistant_ref = self.assistant
        notes_val = str(payload.get("notes", "")).strip()[:2000] or None
        keywords_val = str(payload.get("keywords", "")).strip()[:500] or None

        def _run_ingest():
            temp_path = None
            try:
                fd, name = tempfile.mkstemp(prefix="atlas-upload-", suffix=out_suffix, dir=config.TEMP_DIR)
                temp_path = Path(name)
                if is_binary:
                    with os.fdopen(fd, "wb") as handle:
                        handle.write(data)
                else:
                    with os.fdopen(fd, "w", encoding="utf-8") as handle:
                        handle.write(data)

                def _progress_cb(pct, msg):
                    # Depois de 85% o banco já está sendo gravado: não interromper no meio.
                    if pct < 100:
                        reason = UploadJobManager.heartbeat(job_id)
                        if reason:
                            raise RuntimeError(reason)
                    UploadJobManager.update_job(job_id, pct, msg)

                with guard(config.INGEST_TIMEOUT_SECONDS, lambda: UploadJobManager.heartbeat(job_id)):
                    result = assistant_ref.ingest_by_category(
                        temp_path,
                        friendly_name,
                        code,
                        title,
                        version_label,
                        effective_date or None,
                        notes=notes_val,
                        keywords=keywords_val,
                        progress_callback=_progress_cb,
                    )
                UploadJobManager.complete_job(job_id, result)
            except Exception as exc:
                UploadJobManager.fail_job(job_id, str(exc))
            finally:
                INGEST_LOCK.release()
                if temp_path and temp_path.exists():
                    try:
                        temp_path.unlink()
                    except OSError:
                        pass

        is_async = payload.get("async") is True
        if is_async:
            try:
                t = threading.Thread(target=_run_ingest, daemon=True)
                t.start()
            except Exception:
                INGEST_LOCK.release()
                raise
            self._json({"job_id": job_id, "status": "processing"})
        else:
            _run_ingest()
            job = UploadJobManager.get_job(job_id)
            if job and job.get("status") == "completed":
                self._json(job.get("result") or {})
            else:
                err_msg = (job.get("error") if job else None) or "Falha na ingestão"
                raise ValueError(err_msg)

    def _convert_document(self, payload):
        target_format = str(payload.get("format", "pdf")).lower().lstrip(".")
        doc_code = str(payload.get("doc_code", "")).strip()[:120]
        text_content = str(payload.get("content", "")).strip()
        doc_title = str(payload.get("title", "Documento")).strip()[:200]
        content_b64 = payload.get("content_b64")

        pages_data = None
        friendly_name = "Documento"
        code = "DOC"

        if content_b64:
            import base64
            import binascii
            filename = re.sub(r"[^A-Za-z0-9_.\-]", "_", str(payload.get("filename", "documento")))
            suffix = Path(filename).suffix.lower()
            try:
                raw_bytes = base64.b64decode(content_b64, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError("Arquivo inválido (base64)") from exc

            temp_path = None
            try:
                fd, name = tempfile.mkstemp(prefix="atlas-conv-", suffix=suffix, dir=config.TEMP_DIR)
                temp_path = Path(name)
                with os.fdopen(fd, "wb") as handle:
                    handle.write(raw_bytes)
                with guard(config.CONVERT_TIMEOUT_SECONDS):
                    parsed = DocumentParserFactory.parse_file(temp_path)
                doc_title = payload.get("title") or parsed.get("title") or Path(filename).stem
                code = parsed.get("code") or "DOC"
                pages_data = parsed.get("pages", [])
                text_content = "\n\n".join(p.get("text", "") for p in pages_data)
            finally:
                if temp_path and temp_path.exists():
                    try:
                        temp_path.unlink()
                    except OSError:
                        pass
        elif doc_code:
            doc_data = self.assistant.get_document_with_chunks(doc_code)
            doc = doc_data.get("document")
            if not doc:
                raise ValueError("Documento não encontrado")
            doc_title = doc.get("title", doc_title)
            friendly_name = doc.get("friendly_name", friendly_name)
            code = doc.get("code", code)
            chunks = doc_data.get("chunks", [])

            pages_map = {}
            for ch in chunks:
                p_num = ch.get("page_number", 1)
                if p_num not in pages_map:
                    pages_map[p_num] = {
                        "page_number": p_num,
                        "section_title": ch.get("section_title", f"Página {p_num}"),
                        "text": ch.get("content", "")
                    }
                else:
                    pages_map[p_num]["text"] += "\n\n" + ch.get("content", "")
            pages_data = [pages_map[k] for k in sorted(pages_map.keys())]
            text_content = "\n\n".join(ch.get("content", "") for ch in chunks)

        if not text_content and not pages_data:
            raise ValueError("Nenhum conteúdo para conversão")

        file_bytes = DocumentConverter.convert_text_to_format(
            title=doc_title,
            content=text_content,
            target_format=target_format,
            pages=pages_data,
            code=code,
            friendly_name=friendly_name
        )

        mime_map = {
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "txt": "text/plain; charset=utf-8",
            "md": "text/markdown; charset=utf-8",
            "rtf": "application/rtf",
            "odt": "application/vnd.oasis.opendocument.text",
            "html": "text/html; charset=utf-8"
        }
        content_type = mime_map.get(target_format, "application/octet-stream")
        safe_filename = re.sub(r"[^A-Za-z0-9_.\-]", "_", f"{doc_title}.{target_format}")

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Disposition", f'attachment; filename="{safe_filename}"')
        self.send_header("Content-Length", str(len(file_bytes)))
        self.end_headers()
        self.wfile.write(file_bytes)

    def _load_samples(self):
        samples = [
            ("MO_43000_Imobiliario_PF.zip", "MO 43000 - Imobiliário PF", "MO_43000"),
            ("Normativo_Rendas_v1.rtf", "Normativo Rendas", "MN_RENDAS_002"),
            ("Normativo_Consignado_v1.rtf", "Normativo Consignado", "CO_CONSIGNADO_010"),
            ("MN_HAB_001_v1_Fev2026.txt", "Habitação SBPE", "MN_HAB_001"),
        ]
        results = []
        for filename, friendly_name, code in samples:
            path = config.SAMPLE_DATA_DIR / filename
            if path.exists():
                results.append(self.assistant.ingest_by_category(path, friendly_name, custom_code=code))
        self._json({"status": "samples_loaded", "results": results})


def create_server(
    assistant: AtlasAssistant,
    token: str,
    port: int = config.SERVER_PORT,
    update_manager=None,
):
    return AtlasHTTPServer((config.SERVER_HOST, port), assistant, token, update_manager)


def run_server(port=config.SERVER_PORT):
    import secrets

    config.migrate_legacy_data()
    token = secrets.token_urlsafe(32)
    server = create_server(AtlasAssistant(), token, port)
    print(f"Atlas em http://{config.SERVER_HOST}:{server.server_port}/?token={token}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
