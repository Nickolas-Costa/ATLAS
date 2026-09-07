# Changelog — Atlas

Todos os lançamentos seguem [Semantic Versioning](https://semver.org):
`MAJOR.MINOR.PATCH` (ex: `V1.3.4` → tag `v1.3.4`).

- `MAJOR`: quebra de compatibilidade (mudança de API, formato do banco, protocolo).
- `MINOR`: nova funcionalidade compatível (nova ferramenta, novo formato de documento).
- `PATCH`: correção compatível (bugfix, ajuste visual, texto).

Releases são marcados com tags anotadas `vX.Y.Z` na branch `master`.
Trabalho em andamento vive em branches `redesign/...`, `feat/...` ou `fix/...`.

## [Unreleased]

## [0.1.0] — 2026-09-07 — Rebrand Atlas (branch `redesign/atlas-v1.0.0`)

### Added
- Identidade Atlas: tokens do `docs/DESIGN.md v1.0` (Atlas Blue `#4C8DFF`,
  superfícies, raios, Inter, ícones Lucide outline, motion funcional).
- Assets provisórios da marca em `ui/assets/` (símbolo, mono, ícone de app,
  favicon). Geometria final ainda pendente — ver `docs/DESIGN.md §32`.
- Entrada desktop `app.py` + `Atlas.bat` (janela própria via pywebview
  quando instalado; fallback para navegador local).
- `VERSION`, `CHANGELOG.md`, `docs/PRODUCT.md`, `docs/ARCHITECTURE.md`.
- Migração automática do banco legado `caixa_rag.sqlite` → `atlas.sqlite`.

### Changed
- Rebrand geral `CAIXA RAG` → **Atlas** (código, UI, docs, scripts).
  `CaixaRAGAssistant` → `AtlasAssistant` (alias legado mantido).
  `CAIXA_GLOSSARY` → `ATLAS_GLOSSARY` (alias legado mantido).
- `DOCS/` → `docs/` (minúsculo, conforme `DECISIONS §28`).
- UX search-first: Atlas Search no topo, Citation Inspector lateral,
  navegação Início/Buscar/Documentos/Ferramentas/Configurações.
- Removidos padrões anti-Slop: glow, neon, glassmorphism dominante,
  gradientes em botões, emojis como linguagem da UI, fontes externas
  (offline-first: sem Google Fonts).
- Pasta do projeto unificada em `Atlas/` (eliminado o nível `RAG-CAIXA/`).

### Deprecated
- `start.bat` (mantido como shim que chama `Atlas.bat`).
- Nomes `CaixaRAGAssistant`, `CAIXA_GLOSSARY`, `caixa_rag.sqlite`.

### Notes
- Plano legado `implementation_plan.md` (proposta `Cognitus`, motion
  decorativo) foi arquivado em `docs/archive/` e está **substituído** pelas
  decisões do Atlas (`docs/DECISIONS.md` + `docs/DESIGN.md`).
