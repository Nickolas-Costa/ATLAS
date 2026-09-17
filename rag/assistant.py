"""
Orquestrador Principal do Atlas com Suporte a Histórico e Atlas Search
Segue docs/DECISIONS.md: IA é capacidade, nunca a fonte (fonte = documento/versão/trecho).
"""

import uuid
from typing import Dict, Any, List, Optional
from pathlib import Path
from core.crud import GlossaryManager, ProfessionsManager
from core.database import DatabaseManager
from core.vector_store import LocalVectorStore
from core.models import AssistantResponse
from rag.versioning import VersioningManager
from rag.retriever import HybridRetriever
from rag.llm_engine import LocalLLMEngine

class AtlasAssistant:
    def __init__(self):
        self.db = DatabaseManager()
        self.vector_store = LocalVectorStore()
        self.versioning = VersioningManager(self.db, self.vector_store)
        self.retriever = HybridRetriever(self.db, self.vector_store)
        self.llm_engine = LocalLLMEngine()
        self.glossary = GlossaryManager(self.db)
        self.professions = ProfessionsManager(self.db)

    def ask(
        self,
        question: str,
        session_id: Optional[str] = None,
        save_history: bool = True,
        friendly_filter: Optional[str] = None,
        use_llm: bool = False
    ) -> AssistantResponse:
        """Processa a consulta com busca híbrida, gera parecer com dupla perspectiva e gerencia histórico."""
        question = (question or "").strip()
        if not question:
            # Consulta vazia nunca é salva nem auditada.
            return AssistantResponse(
                answer="Digite uma pergunta para consultar os normativos.",
                final_decision="",
                conservative_view="",
                business_view="",
                citations=[],
                confidence=0.0,
                is_grounded=False,
                query="",
                processing_time_ms=0.0,
                active_normatives_consulted=[]
            )
        retrieved_chunks = self.retriever.retrieve(
            query=question,
            top_k=5,
            only_active=True,
            friendly_filter=friendly_filter
        )

        response = self.llm_engine.generate_response(question, retrieved_chunks, use_llm=use_llm)

        if save_history and session_id:
            self.db.save_chat_message(
                session_id=session_id,
                sender="user",
                text=question
            )
            self.db.save_chat_message(
                session_id=session_id,
                sender="bot",
                text=response.answer,
                final_decision=response.final_decision,
                citations=[c.to_dict() for c in response.citations]
            )

        if save_history:
            self.db.log_query(
                query=question,
                answer=response.answer,
                confidence=response.confidence,
                is_grounded=response.is_grounded,
                citations=[c.to_dict() for c in response.citations],
                elapsed_ms=response.processing_time_ms
            )

        return response

    def ingest_by_category(
        self,
        file_path: Path,
        friendly_name: str,
        custom_code: Optional[str] = None,
        custom_title: Optional[str] = None,
        custom_version_label: Optional[str] = None,
        custom_effective_date: Optional[str] = None,
        notes: Optional[str] = None,
        keywords: Optional[str] = None,
        progress_callback: Optional[Any] = None,
    ) -> Dict[str, Any]:
        return self.versioning.ingest_document_by_category(
            file_path=file_path,
            friendly_name=friendly_name,
            custom_code=custom_code,
            custom_title=custom_title,
            custom_version_label=custom_version_label,
            custom_effective_date=custom_effective_date,
            notes=notes,
            keywords=keywords,
            progress_callback=progress_callback,
        )

    def instant_search(self, term: str) -> Dict[str, Any]:
        return self.retriever.instant_search(term)

    # --- Gestão de Sessões de Chat ---

    def create_new_chat_session(self, title: str = "Nova Consulta") -> str:
        s_id = f"chat_{uuid.uuid4().hex[:8]}"
        self.db.create_chat_session(s_id, title)
        return s_id

    def list_chat_sessions(self) -> List[Dict[str, Any]]:
        self.db.prune_empty_sessions()
        return self.db.list_chat_sessions()

    def prune_empty_sessions(self) -> int:
        return self.db.prune_empty_sessions()

    def get_chat_session_messages(self, session_id: str) -> List[Dict[str, Any]]:
        return self.db.get_session_messages(session_id)

    def delete_chat_session(self, session_id: str):
        self.db.delete_chat_session(session_id)

    def delete_all_chat_sessions(self) -> int:
        return self.db.delete_all_chat_sessions()

    def get_catalog(self, include_superseded: bool = False) -> List[Dict[str, Any]]:
        return self.db.list_documents(include_superseded=include_superseded)

    def get_audit_trail(self, limit: int = 50) -> List[Dict[str, Any]]:
        return self.db.get_audit_logs(limit=limit)

    def get_document_with_chunks(self, code: str) -> Dict[str, Any]:
        """Documento + trechos para o visualizador interno."""
        doc = self.db.get_document_by_code(code or "")
        if doc is None:
            raise ValueError("Documento não encontrado")
        meta = {
            "doc_id": doc.doc_id,
            "code": doc.code,
            "friendly_name": doc.friendly_name,
            "title": doc.title,
            "version_label": doc.version_label,
            "effective_date": doc.effective_date,
            "file_type": doc.file_type,
            "total_chunks": doc.total_chunks,
        }
        return {"document": meta, "chunks": self.db.get_chunks_by_doc(doc.doc_id)}

    def delete_document(self, doc_id: str) -> bool:
        """Exclui documento, trechos, vetores e arquivo do disco."""
        if not (doc_id or "").strip():
            raise ValueError("doc_id obrigatório")
        self.vector_store.purge_document_vectors(doc_id.strip())
        self.db.purge_document_and_chunks(doc_id.strip())
        return True

    def purge_sample_documents(self) -> Dict[str, Any]:
        """Remove todos os documentos de demonstração (amostras)."""
        sample_codes = {"MO_43000", "MN_RENDAS_002", "CO_CONSIGNADO_010", "MN_HAB_001"}
        docs = self.db.list_documents(include_superseded=True)
        purged_count = 0
        for doc in docs:
            if doc.get("code") in sample_codes:
                self.delete_document(doc["doc_id"])
                purged_count += 1
        return {"status": "samples_purged", "purged_count": purged_count}

    def get_glossary_terms(self) -> Dict[str, str]:
        return self.glossary.list()

    def add_glossary_term(self, term: str, definition: str) -> Dict[str, str]:
        return self.glossary.add(term, definition)

    def update_glossary_term(
        self, term: str, new_term: Optional[str] = None, definition: Optional[str] = None
    ) -> Dict[str, str]:
        return self.glossary.update(term, new_term, definition)

    def delete_glossary_term(self, term: str) -> bool:
        return self.glossary.delete(term)

    def list_professions(self) -> List[Dict[str, Any]]:
        return self.professions.list()

    def add_profession(self, name: str, category: str = "formal", keywords: str = "",
                       code: str = "", synonyms: str = "") -> Dict[str, Any]:
        return self.professions.add(name, category, keywords, code, synonyms)

    def update_profession(
        self, prof_id: Any, name: Optional[str] = None,
        category: Optional[str] = None, keywords: Optional[str] = None,
        code: Optional[str] = None, synonyms: Optional[str] = None,
    ) -> Dict[str, Any]:
        return self.professions.update(prof_id, name, category, keywords, code, synonyms)

    def delete_profession(self, prof_id: Any) -> bool:
        return self.professions.delete(prof_id)

    def match_profession(self, description: str, top_k: int = 3, category: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.professions.match(description, top_k, category)

    def restore_professions(self) -> Dict[str, Any]:
        import config

        return self.professions.restore_defaults(config.PROFESSIONS_SEED)

    def normalize_matricula(self, text: str) -> Dict[str, Any]:
        from core.texttools import normalize_matricula

        return normalize_matricula(text).to_dict()

    def organize_matricula(self, text: str) -> Dict[str, Any]:
        """Reordena com IA local sem remover informação (com verificação)."""
        from core.texttools import normalize_matricula, preservation_check

        base = normalize_matricula(text)
        model = self.llm_engine.get_model() if hasattr(self.llm_engine, "get_model") else getattr(self.llm_engine, "_llama_model", None)
        if model is None:
            raise ValueError("Modelo local ausente — organize exige IA instalada")
        prompt = (
            "Reescreva o texto abaixo em ordem lógica (identificação, números, "
            "datas, demais dados), SEM remover, alterar ou inventar nenhuma "
            "informação. Responda SOMENTE com o texto reorganizado.\n\n"
            f"Texto:\n{base.normalized}"
        )
        try:
            output = model(prompt, max_tokens=400, temperature=0.0)
            organized = output["choices"][0]["text"].strip()
        except Exception as exc:
            raise ValueError(f"Falha na organização: {exc}") from exc
        check = preservation_check(base.normalized, organized)
        return {"organized": organized, "verification": check}


# Alias legado (rebrand CAIXA RAG -> Atlas). Não usar em código novo.
CaixaRAGAssistant = AtlasAssistant
