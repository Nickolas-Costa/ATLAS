"""
Configurações Centrais do Atlas (100% Offline & Seguro, local-first)
"""

import os
import shutil
from pathlib import Path

# Diretórios Base
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DOCS_DIR = DATA_DIR / "documents"
ARCHIVE_DIR = DATA_DIR / "archived_versions"
DB_PATH = DATA_DIR / "atlas.sqlite"
LEGACY_DB_PATH = DATA_DIR / "caixa_rag.sqlite"
VECTOR_INDEX_PATH = DATA_DIR / "vector_index.json"
MODELS_DIR = BASE_DIR / "models"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
UI_DIR = BASE_DIR / "ui"

# Garantir que os diretórios essenciais existam
for folder in [DATA_DIR, DOCS_DIR, ARCHIVE_DIR, MODELS_DIR, SAMPLE_DATA_DIR]:
    folder.mkdir(parents=True, exist_ok=True)

# Migração automática do banco legado (rebrand CAIXA RAG -> Atlas)
if not DB_PATH.exists() and LEGACY_DB_PATH.exists():
    shutil.copy2(LEGACY_DB_PATH, DB_PATH)

# Configurações de Rede e Segurança (Air-gapped)
SERVER_HOST = "127.0.0.1"  # Restrito a localhost
SERVER_PORT = 8080
ALLOW_EXTERNAL_CONNECTIONS = False
ENABLE_TELEMETRY = False

# Configurações do RAG & Chunking
CHUNK_SIZE = 600           # Tamanho do chunk em caracteres
CHUNK_OVERLAP = 120        # Sobreposição semântica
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
