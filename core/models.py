"""
Modelos de Dados e Schemas do Atlas (Documentos, Chunks, Citações, Respostas)
"""

from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any
from datetime import datetime

@dataclass
class DocumentMetadata:
    doc_id: str                      # Identificador único (hash ou UUID)
    code: str                        # Código do normativo (ex: MN_HAB_001, CO_123, TAB_TAXAS)
    friendly_name: str               # Nome Amigável / Categoria (ex: "Normativo Rendas", "Habitação SBPE")
    title: str                       # Título descritivo
    category: str                    # Categoria
    version: int                     # Número sequencial da versão (1, 2, 3...)
    version_label: str               # Rótulo da versão (ex: "v2 - Março/2026")
    effective_date: str              # Data ou mês de vigência (ex: "2026-03-01")
    filename: str                    # Nome do arquivo original
    file_path: str                   # Caminho no disco
    file_type: str                   # Extensão (.rtf, .pdf, .docx, .xlsx)
    is_active: bool = True           # Se esta é a versão vigente atual
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    superseded_by: Optional[str] = None # doc_id que sobrepôs este documento
    total_pages: int = 1
    total_chunks: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class DocumentChunk:
    chunk_id: str                    # Identificador único do chunk
    doc_id: str                      # ID do documento pai
    doc_code: str                    # Código normativo
    friendly_name: str               # Nome Amigável
    doc_title: str                   # Título do normativo
    version: int                     # Versão do documento
    version_label: str               # Rótulo de versão
    effective_date: str              # Data de vigência
    page_number: int                 # Página ou item
    section_title: str               # Seção / Título do item (ex: "8.1.5 Alçadas")
    content: str                     # Texto do trecho
    table_content: Optional[str] = None # Representação se for tabela
    is_active: bool = True           # Se o chunk está ativo para busca
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class Citation:
    doc_code: str
    friendly_name: str
    doc_title: str
    version_label: str
    effective_date: str
    page_number: int
    section_title: str
    snippet: str
    score: float
    chunk_id: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class AssistantResponse:
    answer: str
    final_decision: str              # Texto pronto para o Quadro de Decisão Final
    conservative_view: str           # Visão do Gerente Rígido / Letra da Norma
    business_view: str               # Visão do Gerente de Negócios / Operacional
    citations: List[Citation] = field(default_factory=list)
    confidence: float = 0.0
    is_grounded: bool = True
    query: str = ""
    processing_time_ms: float = 0.0
    active_normatives_consulted: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["citations"] = [c.to_dict() if isinstance(c, Citation) else c for c in self.citations]
        return data
