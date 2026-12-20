"""
Configurações Centrais do Atlas (100% Offline & Seguro, local-first)
"""

import os
import shutil
import sys
from pathlib import Path

# Recursos empacotados são somente leitura; dados do usuário sobrevivem a upgrades.
SOURCE_DIR = Path(__file__).resolve().parent
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", SOURCE_DIR))
BASE_DIR = RESOURCE_DIR
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else SOURCE_DIR
LOCAL_APP_DATA = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
DATA_ROOT = Path(os.environ.get("ATLAS_DATA_DIR", LOCAL_APP_DATA / "Atlas"))
DATA_DIR = DATA_ROOT / "data"
DOCS_DIR = DATA_DIR / "documents"
ARCHIVE_DIR = DATA_DIR / "archived_versions"
DB_PATH = DATA_DIR / "atlas.sqlite"
LEGACY_DB_PATH = DATA_DIR / "caixa_rag.sqlite"
VECTOR_INDEX_PATH = DATA_DIR / "vector_index.json"
MODELS_DIR = DATA_ROOT / "models"
BRAND_DIR = DATA_ROOT / "brand"
LOGS_DIR = DATA_ROOT / "logs"
TEMP_DIR = DATA_ROOT / "temp"
SAMPLE_DATA_DIR = RESOURCE_DIR / "sample_data"
SEED_DIR = RESOURCE_DIR / "seed_data"
PROFESSIONS_SEED = SEED_DIR / "professions.json"
UI_DIR = RESOURCE_DIR / "ui"
VERSION_FILE = RESOURCE_DIR / "VERSION"
LEGACY_DATA_CANDIDATES = [SOURCE_DIR / "data"]
if APP_DIR != SOURCE_DIR:
    LEGACY_DATA_CANDIDATES.append(APP_DIR / "data")
LEGACY_DATA_DIR = LEGACY_DATA_CANDIDATES[0]

# Garantir que os diretórios essenciais existam
for folder in [DATA_DIR, DOCS_DIR, ARCHIVE_DIR, MODELS_DIR, LOGS_DIR, TEMP_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

def get_gguf_models() -> list[Path]:
    """Retorna lista de arquivos .gguf encontrados nas pastas de modelos (AppData e diretório da aplicação)."""
    candidates = []
    folders = [MODELS_DIR, SOURCE_DIR / "models", APP_DIR / "models"]
    seen = set()
    for folder in folders:
        if folder.exists():
            for gguf in folder.glob("*.gguf"):
                try:
                    resolved = gguf.resolve()
                    if resolved not in seen:
                        seen.add(resolved)
                        candidates.append(gguf)
                except OSError:
                    pass
    return sorted(candidates, key=lambda p: p.name)


def migrate_legacy_data() -> bool:
    """Copia uma instalação antiga uma única vez, sem remover a origem."""
    if DB_PATH.exists():
        return False

    for candidate in LEGACY_DATA_CANDIDATES:
        legacy_db = candidate / "atlas.sqlite"
        if not legacy_db.is_file():
            continue
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("atlas.sqlite", "caixa_rag.sqlite", "vector_index.json"):
            source = candidate / name
            destination = DATA_DIR / name
            if source.is_file() and not destination.exists():
                shutil.copy2(source, destination)
        legacy_documents = candidate / "documents"
        try:
            has_docs = any(DOCS_DIR.iterdir())
        except FileNotFoundError:
            has_docs = False
        if legacy_documents.is_dir() and not has_docs:
            shutil.copytree(legacy_documents, DOCS_DIR, dirs_exist_ok=True)
        return True
    return False


# Migração de nome do banco dentro da nova pasta de dados.
if not DB_PATH.exists() and LEGACY_DB_PATH.exists():
    shutil.copy2(LEGACY_DB_PATH, DB_PATH)

# Configurações de Rede e Segurança (Air-gapped)
SERVER_HOST = "127.0.0.1"  # Restrito a localhost
SERVER_PORT = 0
ALLOW_EXTERNAL_CONNECTIONS = False
ENABLE_TELEMETRY = False
# Pacotes ZIP de normativos chegam a dezenas de MB; o corpo JSON leva o arquivo em base64 (+33%).
MAX_UPLOAD_BYTES = 30 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES * 4 // 3 + 1024 * 1024
UPLOAD_ALLOWED_EXTS = frozenset({
    ".txt", ".md", ".rtf", ".pdf", ".docx", ".docm", ".dotx", ".dotm",
    ".doc", ".dot", ".odt", ".xlsx", ".csv", ".zip"
})

# Configurações do RAG & Chunking
CHUNK_SIZE = 600           # Tamanho do chunk em caracteres
CHUNK_OVERLAP = 120        # Sobreposição semântica
MAX_CHUNKS_PER_DOCUMENT = 20000  # Acima disso o arquivo deve ser dividido

# Proteção contra travamentos na ingestão/conversão de documentos
INGEST_TIMEOUT_SECONDS = 300      # Tempo total máximo de uma ingestão
INGEST_IDLE_SECONDS = 60          # Sem nenhum sinal de vida nesse intervalo, a tarefa é encerrada
CONVERT_TIMEOUT_SECONDS = 120     # Tempo máximo para converter um arquivo
EMBEDDING_DIM = 256        # Dimensão padrão do vetor
SIMILARITY_THRESHOLD = 0.35 # Score mínimo de relevância
TOP_K_CHUNKS = 5           # Número de trechos contextuais para o LLM

# Padrão Anti-Alucinação Estrito
STRICT_COMPLIANCE_FALLBACK = (
    "Esta informação não consta nos normativos ativos cadastrados no sistema. "
    "Favor verificar se há um normativo ou formulário complementar pendente de upload."
)

# Glossário e Siglas de Domínio (dados operacionais; a marca do produto é Atlas)
ATLAS_GLOSSARY = {
    "MN": "Manual Normativo",
    "CO": "Circular de Operações",
    "OR": "Ordem de Serviço",
    "RH": "Recursos Humanos e Gestão de Pessoas",
    "HAB": "Crédito Imobiliário e Habitação",
    "CCA": "Correspondente CAIXA Aqui",
    "SIACI": "Sistema Integrado de Administração de Carteiras Imobiliárias",
    "SIGA": "Sistema Integrado de Governança e Atendimento",
    "FGTS": "Fundo de Garantia do Tempo de Serviço",
    "SBPE": "Sistema Brasileiro de Poupança e Empréstimo",
    "SFI": "Sistema de Financiamento Imobiliário",
    "SFH": "Sistema Financeiro da Habitação",
    "TR": "Taxa Referencial",
    "IPCA": "Índice Nacional de Preços ao Consumidor Amplo",
    "LTV": "Loan to Value (Percentual Máximo de Financiamento)",
    "DTI": "Debt to Income (Comprometimento de Renda)",
    "PASEP": "Programa de Formação do Patrimônio do Servidor Público"
}

# Alias legado (rebrand CAIXA RAG -> Atlas). Não usar em código novo.
CAIXA_GLOSSARY = ATLAS_GLOSSARY
