# ADR-001 — Leitura de imagens escaneadas (OCR) com ajuda da IA

- **Status:** proposta (não implementar sem pedido explícito).
- **Data:** 2026-09-10.
- **Contexto:** hoje o Atlas só extrai texto de PDFs com camada textual
  (`pypdf`). Conteúdo exclusivamente escaneado (foto/scan) cai no parser
  binário de contingência, que não equivale a suporte confiável.
- **Proposta:** campo de imagem no painel **Ajeitar texto**
  (`.png/.jpg/.tiff`, limite ~5 MB), com fluxo:
  1. upload via `content_b64` (padrão já usado em `/api/upload-category`);
  2. OCR 100% local via Tesseract como **dependência opcional**
     (`ocorrência ausente → erro honesto`, nunca silencioso);
  3. texto extraído cai no pipeline atual (chunking, índice, citações);
  4. botão **Organizar com IA** reaproveitado sobre o texto do OCR, com a
     verificação de preservação já existente.
- **Alternativas consideradas:**
  - OCR em nuvem — **rejeitado**: viola local-first (DECISIONS §6) para
    documentos potencialmente sensíveis.
  - Embutir Tesseract no instalador — **rejeitado por ora**: +~50 MB e
    binários por arquitetura; melhor como pacote opcional separado,
    como o planejado para `llama-cpp`.
  - `ocrmypdf`/vision-LLM local — pesado; reavaliar se o Tesseract não
    atingir qualidade suficiente.
- **Consequências:** nova dependência opcional (`pytesseract` + binário
  Tesseract fora do instalador base); `MAX_UPLOAD_BYTES` próprio para imagens;
  testes com imagem sintética versionada em `tests/fixtures/` (gerada por
  código, sem dado real); manual atualizado.
- **Porta de entrada:** implementar só quando o usuário pedir; este ADR é o
  desenho aprovado para esse momento.
