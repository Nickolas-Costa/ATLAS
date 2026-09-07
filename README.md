# Atlas — Ferramenta de Orientação em meio à Informação (100% Offline)

**Atlas** organiza, encontra, compreende e relaciona informação de trabalho —
sem substituir os sistemas corporativos. Princípio central:

> **O sistema não substitui os sistemas corporativos.
> Ele reduz o trabalho necessário para usá-los.**

Experiência **search-first** (Atlas Search), respostas sempre apoiadas por
fontes (Citation Inspector lateral) e filosofia **local-first**: tudo roda na
máquina, loopback `127.0.0.1`, zero telemetria.

Decisões de produto/engenharia: [`docs/DECISIONS.md`](docs/DECISIONS.md) •
Visual: [`docs/DESIGN.md`](docs/DESIGN.md) •
Produto: [`docs/PRODUCT.md`](docs/PRODUCT.md) •
Arquitetura: [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)

---

## Como executar (app desktop)

No Windows, dê dois cliques em **`Atlas.bat`**
(janela própria do app; requer `pip install pywebview` — sem ele, abre no navegador local).

Ou via linha de comando:

```bash
python app.py            # janela do app (padrão)
python run.py --browser  # forçar navegador
python run.py --no-browser --port 8080
```

Endereço local: `http://127.0.0.1:8080` (nunca exposto à rede).

## Versionamento

SemVer `MAJOR.MINOR.PATCH` — ver [`CHANGELOG.md`](CHANGELOG.md), `VERSION`
e tags `vX.Y.Z`. Versão atual: veja `VERSION`.

## Estrutura

```text
Atlas/
├── VERSION / CHANGELOG.md      # versionamento SemVer
├── app.py / Atlas.bat          # entrada desktop (app, não site)
├── run.py / server.py          # entry alternativo + API local 127.0.0.1
├── config.py                   # caminhos, RAG, ATLAS_GLOSSARY
├── core/                       # models, database (SQLite), vector_store, embedder
├── parsers/                    # txt/md, rtf, pdf, docx, xlsx/csv, zip (offline)
├── rag/                        # chunker, versioning (1-clique), retriever, llm, assistant
├── sample_data/                # documentos de demonstração
├── ui/                         # interface (tokens Atlas) + assets/ (logo provisória)
└── docs/                       # PRODUCT, DESIGN, ARCHITECTURE, DECISIONS, archive/
```
