"""
Divisor Semântico de Texto e Chunker de Normativos com Preservação de Hierarquia e Nome Amigável
"""

import uuid
from typing import List, Dict, Any
import config
from core.models import DocumentMetadata, DocumentChunk

class NormativeChunker:
    def __init__(self, chunk_size: int = config.CHUNK_SIZE, overlap: int = config.CHUNK_OVERLAP):
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk_document(self, doc_meta: DocumentMetadata, parsed_data: Dict[str, Any]) -> List[DocumentChunk]:
        chunks: List[DocumentChunk] = []

        pages = parsed_data.get("pages", [])
        for page in pages:
            page_num = page.get("page_number", 1)
            section_title = page.get("section_title", "Normativo")
            text = page.get("text", "").strip()
            tables = page.get("tables", [])

            # Tabelas
            for table_str in tables:
                if table_str.strip():
                    chunk_id = f"{doc_meta.doc_id}_p{page_num}_tbl_{uuid.uuid4().hex[:6]}"
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        doc_id=doc_meta.doc_id,
                        doc_code=doc_meta.code,
                        friendly_name=doc_meta.friendly_name,
                        doc_title=doc_meta.title,
                        version=doc_meta.version,
                        version_label=doc_meta.version_label,
                        effective_date=doc_meta.effective_date,
                        page_number=page_num,
                        section_title=f"{section_title} [Tabela/Formulário]",
                        content=table_str,
                        table_content=table_str,
                        is_active=True
                    ))

            if not text:
                continue

            if len(text) <= self.chunk_size:
                chunk_id = f"{doc_meta.doc_id}_p{page_num}_{uuid.uuid4().hex[:6]}"
                chunks.append(DocumentChunk(
                    chunk_id=chunk_id,
                    doc_id=doc_meta.doc_id,
                    doc_code=doc_meta.code,
                    friendly_name=doc_meta.friendly_name,
                    doc_title=doc_meta.title,
                    version=doc_meta.version,
                    version_label=doc_meta.version_label,
                    effective_date=doc_meta.effective_date,
                    page_number=page_num,
                    section_title=section_title,
                    content=text,
                    is_active=True
                ))
            else:
                start = 0
                while start < len(text):
                    end = start + self.chunk_size
                    if end < len(text):
                        split_idx = text.rfind("\n", start, end)
                        if split_idx == -1 or split_idx <= start:
                            split_idx = text.rfind(". ", start, end)
                        if split_idx != -1 and split_idx > start:
                            end = split_idx + 1

                    chunk_text = text[start:end].strip()
                    if chunk_text:
                        chunk_id = f"{doc_meta.doc_id}_p{page_num}_{uuid.uuid4().hex[:6]}"
                        chunks.append(DocumentChunk(
                            chunk_id=chunk_id,
                            doc_id=doc_meta.doc_id,
                            doc_code=doc_meta.code,
                            friendly_name=doc_meta.friendly_name,
                            doc_title=doc_meta.title,
                            version=doc_meta.version,
                            version_label=doc_meta.version_label,
                            effective_date=doc_meta.effective_date,
                            page_number=page_num,
                            section_title=section_title,
                            content=chunk_text,
                            is_active=True
                        ))
                    start = end - self.overlap
                    if start >= len(text) or end >= len(text):
                        break

        return chunks
