# AGENTS.md — Atlas

> Instruções operacionais para agentes (IA ou humanos automatizados) que
> alterarem este repositório. Derivado de `docs/DECISIONS.md §29` (regras
> para agentes), `§28` (documentação versionada) e `docs/adr/`.
> **Antes de qualquer decisão relevante, leia:** `docs/PRODUCT.md`,
> `docs/DECISIONS.md`, `docs/ARCHITECTURE.md`, `docs/DESIGN.md`,
> `docs/MANUAL_DE_TESTE.md`, `docs/ROADMAP_FERRAMENTAS.md`.

## 1. O que é (em 30 segundos)

Ferramenta desktop Windows, local-first e 100% offline, que organiza, encontra
e relaciona informação de trabalho **sem substituir os sistemas corporativos**. Python + `http.server` em `127.0.0.1` + pywebview + SQLite + índice vetorial JSON próprio. 
Busca textual (LIKE) + cosseno com boost, limiar `SIMILARITY_THRESHOLD`. IA (GGUF local) é **capacidade, não opção principal nem ativada por padrão**: toda resposta cita documento/versão/trecho sem inventar.

## 2. Regras inegociáveis

1. **A IA nunca é a fonte** (DECISIONS §5). Sem LLM, nada de conclusões sem fundamento.
2. **Local-first e zero telemetria** (§6): sem rede, sem CDN/fonts, sem subida
   de dados. Exceções só explícitas (ex: botão que abre Hugging Face).
3. **Sem dependência nova sem necessidade concreta** (§26). Sem framework JS.
4. **Determinístico primeiro, IA com justificativa** (ferramentas).
5. **Anti-Slop** (DESIGN §28): sem glow/neon/roxo-de-IA/emojis/cards-para-tudo.
6. **Segurança local**: token `X-Atlas-Token` por execução, `Host` validado,
   sem CORS amplo, traversal e ZIP validados, uploads com limite e allowlist.
7. **Nunca commitar/pushar**: `data/`, `*.sqlite`, `vector_index.json`,
   `models/*.gguf`, `packaging/redist/*.exe`, `dist/`, `build/` (.gitignore).
   `sample_data/` e `seed_data/` SÃO versionados (recursos do app).
8. **Dados sigilosos do usuário nunca entram no repo nem no chat.** A pasta
   `%LOCALAPPDATA%\Atlas` nunca é compactada/enviada.
9. **Testes isolados**: tudo em `tempfile`/`ATLAS_DATA_DIR` temporário; nunca
   tocar `%LOCALAPPDATA%\Atlas` real. `DatabaseManager`/`VectorStore` capturam
   `config.*` como default no `def` — em testes, passe caminhos explícitos.
10. **Docs vivos**: mudou decisão fundamental → atualize `docs/` + `CHANGELOG.md`
    (+ `README.md` se visível ao usuário). ADRs em `docs/adr/` (`NNNN-tema.md`).

## 3. Mapa do código

```text
app.py            entrypoint único (mutex, porta dinâmica, token, shutdown)
run.py            shim legado → app.main
server.py         ThreadingHTTPServer; rotas /api/* (auth+Host+limites)
config.py         RESOURCE_DIR (sys._MEIPASS) × DATA_ROOT (%LOCALAPPDATA%/Atlas)
core/             models, database (WAL/FK), vector_store (JSON atômico),
                  embedder (hash local; ST opcional), crud (BaseManager +
                  Glossary/Professions), texttools (normalização)
rag/              chunker, versioning (transacional), retriever,
                  llm_engine (GGUF ou extrativo), assistant (orquestrador)
parsers/          txt/md, rtf, pdf (pypdf), docx, xlsx/csv, zip (endurecido)
mapa/             engine (puro: faixa/taxa/limite/validate/diff), store
                  (versões, municípios, materiais), api (rotas /api/mapa/*);
                  doc em docs/MAPA.md; UI em ui/js/mapa.js + mapa-guia.js +
                  ui/css/mapa.css (carregados sob demanda)
ui/               HTML/CSS/JS vanilla; EntityList (pai) → Glossary/Occupations;
                  boot isolado por init em try/catch
tests/            unittest isolados; test_ui_syntax (trava SyntaxError fatal)
packaging/        Atlas.spec (onedir/windowed), installer/Atlas.iss (por usuário),
                  tools/{atlas_update_helper,import_professions}.py
seed_data/        professions.json (seed idempotente, nunca sobrescreve edição);
                  mapa/habitacional.json (regras padrão; mudou → subir seed_version)
```

## 4. Contratos que não podem quebrar

- **API local autenticada**: toda rota `/api/*` exige `Host` válido +
  `X-Atlas-Token`; mutações são `POST`; erros em JSON `{error}` com status.
- **Resposta fundamentada só com evidência** acima do limiar; confiança em
  `[0,1]`; anônimo (`save_history: false`) não persiste nem audita.
- **Ingestão**: validar parse/chunks/embeddings ANTES de purgar a versão
  vigente; índice em escrita atômica; `file_path` relativo/ID interno.
- **Mapa**: valores em centavos/bps (nunca float); só texto oficial é
  `confirmed`; regra pendente nunca sai como confirmada; histórico nunca é
  apagado; logos/fontes/manual da marca nunca entram no repo (`docs/MAPA.md`).
- **UI**: sem `onclick` inline; `getElementById` precisa existir no HTML
  (test_ui_syntax + contrato cobrem); inits novos entram em `bootSteps`;
  `aria-*`, foco visível, `prefers-reduced-motion`.
- **Build**: `onedir`, `windowed`, sem UPX; `dist/` nunca commitado; VERSION
  única fonte (`VERSION` + spec + installer).

## 5. Comandos

```powershell
python -m unittest discover -s tests -v   # suíte (isolada, ~segundos)
python -m unittest tests.test_ui_syntax -v
python -m compileall -q app.py run.py server.py config.py core rag parsers mapa tests
git diff --check
build_exe.bat --app-only                  # exe; feche o Atlas.exe antes
```

## 6. Fluxo de trabalho padrão

1. Branch `feat/...`/`fix/...`; commits separados por proposta.
2. Testes pertinentes + suíte verde + Edge headless se mexer na UI
   (procurar `Uncaught` no log).
3. Docs (`MANUAL_DE_TESTE`, `README`, `CHANGELOG`) junto do código.
4. Bump SemVer (`VERSION` + `CHANGELOG`), rebuild + smoke
   (`--no-browser` + `ATLAS_DATA_DIR` temporário + TCP), atalho recriado.
5. Push só com aprovação (mas sempre confirme se já pode.); tag `vX.Y.Z` local; release via texto de `RELEASE_DRAFT.md` (arquivo local, fora do git) bumps geralmente com alteração em 0.0.1, 0.1.0 ou 1.0.0 de acordo com a complexidade e tamanho das alterações. 
