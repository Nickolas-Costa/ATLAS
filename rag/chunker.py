"""
Divisor Semântico de Texto e Chunker de Normativos com Preservação de Hierarquia e Nome Amigável
"""

import uuid
from typing import List, Dict, Any
import config
from core.jobguard import checkpoint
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
                    checkpoint()
                    end = self._chunk_end(text, start)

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
                    if end >= len(text):
                        break
                    # A sobreposição nunca pode levar o início para trás: isso
                    # repetia o mesmo trecho para sempre (travamento em 35%).
                    start = max(end - self.overlap, start + 1)

            if len(chunks) > config.MAX_CHUNKS_PER_DOCUMENT:
                raise ValueError(
                    f"Documento gerou mais de {config.MAX_CHUNKS_PER_DOCUMENT} trechos. "
                    "Divida o arquivo em partes menores."
                )

        return chunks

    def _chunk_end(self, text: str, start: int) -> int:
        """Fim do trecho: o melhor ponto de quebra na segunda metade da janela."""
        end = start + self.chunk_size
        if end >= len(text):
            return len(text)
        # Quebrar só depois da metade garante trechos de tamanho útil e avanço real.
        floor = start + self.chunk_size // 2
        for sep in ("\n", ". ", " | ", " "):
            idx = text.rfind(sep, floor, end)
            if idx != -1:
                return idx + 1
        return end
