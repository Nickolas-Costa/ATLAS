"""
Mecanismo de Ingestão e Exclusão Total por Categoria / Nome Amigável (100% Offline)
"""

import uuid
import shutil
import os
import re
import tempfile
from pathlib import Path
from typing import Dict, Any, Optional
import config
from core.models import DocumentMetadata
from core.database import DatabaseManager
from core.vector_store import LocalVectorStore
from parsers.parser_factory import DocumentParserFactory
from rag.chunker import NormativeChunker

class VersioningManager:
    def __init__(self, db: DatabaseManager, vector_store: LocalVectorStore):
        self.db = db
        self.vector_store = vector_store
        self.chunker = NormativeChunker()

    def ingest_document_by_category(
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
        """
        Processa um novo arquivo (RTF, PDF, DOCX, XLSX, ODT, DOC, etc):
        1. Identifica ou recebe a Categoria / Nome Amigável (ex: "Normativo Rendas").
        2. Valida parsing, chunks e embeddings antes de alterar a versão vigente.
        3. Substitui banco e índice com rollback compensatório em caso de falha.
        """
        file_path = Path(file_path)
        if not friendly_name or not friendly_name.strip():
            raise ValueError("friendly_name não pode ser vazio")

        if progress_callback:
            progress_callback(15, f"Lendo e extraindo conteúdo de {file_path.name}...")

        # Parsing e chunking terminam antes de qualquer alteração da versão vigente.
        parsed = DocumentParserFactory.parse_file(file_path)

        notes_text = (notes or "").strip()
        keywords_text = (keywords or "").strip()
        if notes_text or keywords_text:
            # Observações do usuário viram seção própria (citável como o resto).
            extra = "Observações do usuário ao anexar."
            if notes_text:
                extra += f"\n{notes_text}"
            if keywords_text:
                extra += f"\nPalavras-chave: {keywords_text}"
            pages = list(parsed.get("pages", []))
            pages.append({
                "page_number": (parsed.get("total_pages", len(pages)) or len(pages)) + 1,
                "section_title": "Observações do usuário",
                "text": extra,
                "tables": [],
            })
            parsed["pages"] = pages
            parsed["total_pages"] = len(pages)

        raw_code = (custom_code or parsed.get("code") or file_path.stem).upper().replace(" ", "_")
        code = re.sub(r"[^A-Z0-9_.\-]", "_", raw_code).strip("._-") or "DOCUMENTO"
        safe_source_name = re.sub(r"[^A-Za-z0-9_.\-]", "_", file_path.name).strip("._-") or "documento.txt"
        title = custom_title or parsed.get("title") or file_path.stem
        category = friendly_name
        version_label = custom_version_label or parsed.get("version_label", "v1 - Vigente")
        effective_date = custom_effective_date or parsed.get("effective_date", "2026-03-01")

        # 2. Localizar versão anterior por Nome Amigável ou Código
        existing_doc = self.db.find_latest_by_friendly_name_or_code(friendly_name)
        if not existing_doc and custom_code:
            existing_doc = self.db.find_latest_by_friendly_name_or_code(code)

        new_version_num = 1
        purged_info = None

        if existing_doc:
            new_version_num = existing_doc.version + 1
            purged_info = {
                "old_doc_id": existing_doc.doc_id,
                "old_friendly_name": existing_doc.friendly_name,
                "old_version": existing_doc.version,
                "old_version_label": existing_doc.version_label
            }
        # Gerar ID e metadados sem persistir a nova versão ainda.
        doc_id = f"{code}_v{new_version_num}_{uuid.uuid4().hex[:6]}"
        dest_filename = f"{doc_id}_{safe_source_name}"
        dest_path = config.DOCS_DIR / dest_filename

        # 4. Criar metadados
        doc_meta = DocumentMetadata(
            doc_id=doc_id,
            code=code,
            friendly_name=friendly_name,
            title=title,
            category=category,
            version=new_version_num,
            version_label=version_label,
            effective_date=effective_date,
            filename=file_path.name,
            file_path=str(dest_path),
            file_type=file_path.suffix.lower(),
            is_active=True,
            total_pages=parsed.get("total_pages", 1)
        )

        if progress_callback:
            progress_callback(35, "Fragmentando documento em trechos semânticos...")

        chunks = self.chunker.chunk_document(doc_meta, parsed)
        if not chunks or any(not chunk.content or not chunk.content.strip() for chunk in chunks):
            raise ValueError("Documento não gerou chunks válidos e não pode substituir a versão vigente")
        doc_meta.total_chunks = len(chunks)

        if progress_callback:
            progress_callback(60, f"Gerando vetores de busca para {len(chunks)} trechos...")

        old_doc_id = existing_doc.doc_id if existing_doc else ""
        new_vector_state = self.vector_store.prepare_replacement(old_doc_id, chunks)
        old_vector_state = self.vector_store.snapshot()

        if progress_callback:
            progress_callback(85, "Gravando arquivo e atualizando banco de dados...")

        temp_path = None
        index_committed = [False]
        try:
            fd, temp_name = tempfile.mkstemp(
                prefix=f".{dest_filename}.", suffix=".tmp", dir=config.DOCS_DIR
            )
            os.close(fd)
            temp_path = Path(temp_name)
            shutil.copy2(file_path, temp_path)
            os.replace(temp_path, dest_path)
            temp_path = None

            def commit_vector_index():
                self.vector_store.commit_state(new_vector_state)
                index_committed[0] = True

            self.db.replace_document_and_chunks(
                doc_meta,
                chunks,
                old_doc_id=old_doc_id or None,
                before_commit=commit_vector_index,
            )
        except Exception:
            if index_committed[0]:
                try:
                    self.vector_store.commit_state(old_vector_state)
                except Exception as restore_exc:
                    raise RuntimeError(
                        "Falha na ingestão e também na restauração do índice vetorial"
                    ) from restore_exc
            if dest_path.exists():
                try:
                    dest_path.unlink()
                except OSError:
                    pass
            raise
        finally:
            if temp_path is not None and temp_path.exists():
                temp_path.unlink()

        if existing_doc and existing_doc.file_path:
            old_path = Path(existing_doc.file_path)
            if old_path != dest_path and old_path.exists():
                try:
                    old_path.unlink()
                except OSError as exc:
                    print(f"[Versioning] Aviso ao remover arquivo substituído: {exc}")

        if progress_callback:
            progress_callback(100, "Concluído com sucesso!")

        return {
            "status": "success",
            "message": f"{friendly_name} (v{new_version_num}) indexado com sucesso!",
            "doc_id": doc_id,
            "code": code,
            "friendly_name": friendly_name,
            "title": title,
            "version": new_version_num,
            "version_label": version_label,
            "effective_date": effective_date,
            "total_chunks": len(chunks),
            "purged": purged_info
        }
