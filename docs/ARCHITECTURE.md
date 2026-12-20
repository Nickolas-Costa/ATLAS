# Atlas — Arquitetura

> Estado técnico atual e direção alvo (`DECISIONS.md §7`).
> Complexidade só entra com problema concreto que a justifique.

## Estado atual (v0.7.0) — app desktop, Python no back

```
app.py                →  entrypoint único (janela pywebview; fallback navegador)
                         instância única (mutex), porta dinâmica, token por execução,
                         shutdown limpo; --browser / --no-browser / --port
run.py                →  shim de compatibilidade (chama app.main)
server.py             →  ThreadingHTTPServer stdlib, só loopback 127.0.0.1,
                         auth por X-Atlas-Token, validação de Host, sem CORS amplo,
                         sem telemetria
  GET  /api/meta (versão + llm_available/pdf_available + models_dir)
       /api/catalog /api/instant-search (Atlas Search) /api/chat-sessions
       /api/chat-messages /api/audit /api/glossary /api/professions /api/document
       /api/document-file /api/upload-progress
  POST /api/query /api/new-session /api/delete-session /api/prune-sessions
       /api/upload-category /api/load-samples /api/delete-document
       /api/cancel-upload /api/purge-samples /api/convert-document
       /api/delete-all-sessions
       /api/glossary/{add,update,delete} /api/professions/{add,update,delete,match,restore}
       /api/tools/{normalize-matricula,organize-matricula}
       /api/open-models-{page,folder}
  GET  /api/mapa/{snapshot,ruleset,diff,history,seed-update,municipalities,
                  materials,brand-status,brand}   (delegado a mapa/api.py)
  POST /api/mapa/{ruleset/{validate,save,restore-default,restore-version},
                  classify,municipalities/{save,delete},materials/{save,delete},
                  brand/open-folder}
mapa/               →  módulo Mapa (docs/MAPA.md): engine (motor puro), store
                        (versões das regras, municípios, materiais no
                        atlas.sqlite), api (handlers das rotas); sem dependência nova
rag/assistant.py    →  AtlasAssistant (orquestrador; alias legado CaixaRAGAssistant)
rag/                →  chunker, versioning (substituição validada e transacional),
                        retriever (similaridade de cosseno + boost textual +
                        glossário; limiar SIMILARITY_THRESHOLD), llm_engine
                        (GGUF local ou resposta extrativa; IA desacoplada)
core/               →  models, database (SQLite atlas.sqlite; migra do legado
                        caixa_rag.sqlite; WAL/FK/busy_timeout), vector_store
                        (índice JSON atômico, com modelo/dimensão), embedder local,
                        crud (BaseManager + Glossary/Professions), texttools
parsers/            →  txt/md, rtf, pdf (via pypdf), docx, xlsx/csv, zip
                        (todos offline; ZIP com limites anti-traversal/bomb)
ui/                 →  HTML/CSS/JS estáticos + assets/ (identidade oficial);
                        Home hub para Busca, Biblioteca, Ferramentas e Matrícula
seed_data/          →  professions.json (seed idempotente, embutido no build);
                        mapa/habitacional.json (regras padrão versionadas)
tests/              →  unittest isolados (jornada, segurança, UI, sintaxe JS)
data do usuário     →  %LOCALAPPDATA%\Atlas (gitignored; migra uma vez do legado)
                        documents/, atlas.sqlite, vector_index.json, models/,
                        logs/, webview/, brand/ (logos/fontes do Mapa, fornecidos
                        pelo usuário; config.BRAND_DIR; nunca no repositório)
```

Fluxo de documentos: **Parsing → Chunking → Embeddings → Indexação/recuperação**,
com versionamento por categoria (nova versão validada substitui a anterior).

> Nota: versões anteriores deste documento citavam “BM25” e uma busca
> “híbrida” genérica. A implementação real é similaridade de cosseno sobre
> embeddings locais + boost de correspondência exata + expansão de siglas +
> busca SQL `LIKE` separada (Atlas Search), com descarte abaixo do limiar.

## Direção futura — Tauri v2 (fase futura, sem implementação)

> O Tauri v2 é uma evolução plausível (shell nativo, updater assinado), mas
> **nada dele existe neste repositório** — não há `package.json`, projeto Rust,
> config Tauri ou sidecar. Não deve ser lido como estado atual.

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

## Atualização in-app (planejada)

O fluxo pretendido consulta releases estáveis do repositório oficial no GitHub
em background, valida o instalador antes de executá-lo e usa o instalador Inno
Setup já existente por usuário. O updater não está implementado. Requisitos,
etapas e critérios de aceite estão em `docs/UPDATE_PLAN.md`.
