"""
Mecanismo de Ingestão e Exclusão Total por Categoria / Nome Amigável (100% Offline)
"""

import uuid
import shutil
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
        custom_effective_date: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Processa um novo arquivo (RTF, PDF, DOCX, XLSX):
        1. Identifica ou recebe a Categoria / Nome Amigável (ex: "Normativo Rendas").
        2. Se já existir uma versão anterior cadastrada com esse Nome Amigável / Código:
           - Realiza a EXCLUSÃO TOTAL E IMEDIATA dos vetores e dados antigos (liberando RAM e disco).
        3. Indexa a nova versão com isolamento e precisão.
        """
        # 1. Parsing do documento
        parsed = DocumentParserFactory.parse_file(file_path)

        code = (custom_code or parsed.get("code") or file_path.stem).upper().replace(" ", "_")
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
            # EXCLUSÃO TOTAL IMEDIATA (Purge)
            self.vector_store.purge_document_vectors(existing_doc.doc_id)
            self.db.purge_document_and_chunks(existing_doc.doc_id)
            print(f"[Versioning] Exclusão total da versão anterior concluída: {existing_doc.friendly_name} v{existing_doc.version}")

        # 3. Gerar ID e persistir novo arquivo
        doc_id = f"{code}_v{new_version_num}_{uuid.uuid4().hex[:6]}"
        dest_filename = f"{code}_v{new_version_num}_{file_path.name}"
        dest_path = config.DOCS_DIR / dest_filename

        shutil.copy2(file_path, dest_path)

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

        # 5. Gerar Chunks
        chunks = self.chunker.chunk_document(doc_meta, parsed)
        doc_meta.total_chunks = len(chunks)

        # 6. Inserir no Banco e Vetores
        self.db.insert_document(doc_meta)
        self.db.insert_chunks(chunks)
        self.vector_store.add_chunks(chunks)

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
