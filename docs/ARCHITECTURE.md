# Atlas — Arquitetura

> Estado técnico atual e direção alvo (`DECISIONS.md §7`).
> Complexidade só entra com problema concreto que a justifique.

## Estado atual (v0.1.x) — app leve, Python no back

```
Atlas.bat / app.py  →  janela desktop própria (pywebview, opcional)
                        fallback: navegador em http://127.0.0.1:8080
run.py              →  entry alternativo (flags --app/--browser/--no-browser)
server.py           →  HTTPServer stdlib, só loopback 127.0.0.1, sem telemetria
  GET  /api/catalog /api/instant-search (Atlas Search) /api/chat-sessions
       /api/chat-messages /api/audit /api/glossary /api/load-samples
  POST /api/query /api/new-session /api/delete-session /api/upload-category
rag/assistant.py    →  AtlasAssistant (orquestrador; alias legado CaixaRAGAssistant)
rag/                →  chunker, versioning (1-clique/sobreposição), retriever
                       (híbrido vetorial+BM25+glossário), llm_engine (GGUF local
                       ou resposta extrativa; IA desacoplada por construção)
core/               →  models, database (SQLite atlas.sqlite; migra do legado
                       caixa_rag.sqlite), vector_store, embedder local
parsers/            →  txt/md, rtf, pdf, docx, xlsx/csv, zip (todos offline)
ui/                 →  HTML/CSS/JS estáticos + assets/ (logo provisória SVG)
data/ (gitignored)  →  documents/, archived_versions/, atlas.sqlite,
                       vector_index.json
```

Fluxo de documentos: **Parsing → Chunking → Embeddings → Indexação/recuperação**,
com versionamento por categoria (nova versão sobrepõe a anterior).

## Direção alvo — Tauri v2 (quando houver necessidade concreta)

```
Tauri v2 (janela + núcleo desktop/Rust)
├── Interface: React + TypeScript + Vite (+ Design System deste repo)
├── Núcleo: comandos Tauri ↔ Python sidecar (documentos, busca/RAG)
└── Armazenamento: SQLite local
```

Migração incremental, sem reescrever tudo de uma vez (`DECISIONS §25`):
fundação → shell → Design System → biblioteca → busca textual →
versões/fontes/citações → ferramentas → semântica → IA/RAG → Inspector avançado.

## Regras

- Loopback estrito (`127.0.0.1`), zero telemetria, sem dependência de rede
  (sem Google Fonts/CDN — Inter será empacotada no build Tauri; hoje usa
  stack do sistema com `Inter` em primeiro).
- Sem nova dependência sem: problema concreto, custo de manutenção avaliado
  e ausência de solução já presente (`DECISIONS §26`).
- Versionamento SemVer (`VERSION` + `CHANGELOG.md` + tags `vX.Y.Z`).
