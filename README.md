# CAIXA RAG & Assistente de Decisões Normativas (100% Offline)

Sistema autônomo e seguro para consulta, interpretação e emissão de pareceres baseados em normativos internos, manuais e formulários mensais da **Caixa Econômica Federal**.

---

## 🚀 Principais Funcionalidades

1. **100% Offline e Air-Gapped (Privacidade Bancária Máxima)**:
   - Todo o processamento (parsing, geração de vetores, busca híbrida e inferência) roda **exclusivamente na máquina local**.
   - O servidor local liga-se estritamente à interface de loopback `127.0.0.1`.
   - Zero telemetria ou envio de dados para nuvem ou servidores externos.

2. **Ingestão em 1-Clique & Sobreposição Automática**:
   - Ao anexar uma nova versão mensal de um formulário ou circular (ex: `MN_HAB_001_v2_Mar2026`), o sistema identifica o código correspondente e:
     - Marca a versão anterior como **Sobreposta (`SUPERSEDED`)**.
     - Desativa os trechos antigos da busca ativa no banco vetorial.
     - Indexa a nova versão imediatamente mantendo a rastreabilidade histórica.

3. **Recuperação Híbrida & Blindagem Anti-Alucinação**:
   - Combina **similaridade vetorial densa** com **busca léxica exata (BM25)** e **expansão por glossário CAIXA** (ex: FGTS, SFH, SBPE, LTV, DTI, SIACI, SIGA).
   - Se uma pergunta não possuir embasamento factual nos documentos cadastrados, o sistema emite o alerta de conformidade padrão: *"Esta informação não consta nos normativos ativos cadastrados"*.

4. **Interface Moderna com Tela Dividida (*Split-Screen*)**:
   - **Coluna Esquerda**: Chat conversacional com pareceres estruturados e cópia em 1-clique para e-mails institucionais.
   - **Coluna Direita**: Auditor de fontes em tempo real com snippets originais, percentual de relevância e página do normativo.

5. **Trilha de Auditoria & Matriz de Versões**:
   - Registro local de cada consulta realizada, tempo de resposta e fontes citadas.
   - Catálogo visual com filtros para visualizar normativos vigentes e histórico de versões sobrepostas.

---

## 📂 Estrutura do Projeto

```text
caixa-rag-assistant/
├── config.py                 # Configurações centrais, caminhos e glossário CAIXA
├── run.py                    # Script de inicialização automática
├── server.py                 # Servidor de API REST local (127.0.0.1)
├── start.bat                 # Inicializador 1-clique para Windows
├── core/
│   ├── models.py             # Schemas (DocumentMetadata, Chunk, Citation, etc.)
│   ├── database.py           # Gerenciador SQLite relacional de catálogo e auditoria
│   ├── vector_store.py       # Banco vetorial embutido com filtro de versões
│   └── embedder.py           # Motor de embeddings local autônomo
├── parsers/
│   ├── base.py               # Interface base de parsing
│   ├── text_parser.py        # Parser de TXT e Markdown com extração de metadados
│   ├── pdf_parser.py         # Parser de PDFs normativos
│   ├── docx_parser.py        # Parser nativo de documentos Word DOCX
│   ├── xlsx_parser.py        # Parser nativo de planilhas Excel e tabelas
│   └── parser_factory.py     # Roteador universal de arquivos
├── rag/
│   ├── chunker.py            # Particionador semântico de documentos e tabelas
│   ├── versioning.py         # Motor de 1-Clique & Sobreposição atômica
│   ├── retriever.py          # Busca híbrida (vetores + palavras-chave + glossário)
│   ├── llm_engine.py         # Motor de inferência local (GGUF / Raciocínio estruturado)
│   └── assistant.py          # Orquestrador central do RAG
├── sample_data/              # Documentos de demonstração CAIXA (v1 e v2)
└── ui/                       # Interface Desktop Web Moderna
    ├── index.html            # Layout da aplicação
    ├── css/styles.css        # Design System CAIXA, Dark Theme e Glassmorphism
    └── js/app.js             # Lógica reativa do chat, inspetor e upload
```

---

## 💻 Como Executar

No Windows, dê dois cliques em:
```cmd
start.bat
```
Ou via linha de comando no diretório do projeto:
```bash
python run.py
```

A interface abrirá automaticamente no navegador no endereço seguro:
`http://127.0.0.1:8080`
