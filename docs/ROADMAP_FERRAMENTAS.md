# Roadmap de Ferramentas — Atlas

Pequenas utilidades de produtividade (DECISIONS §3.3/§11). Regra: determinístico
primeiro, IA só com justificativa, nada vira outro sistema.

## Prioridade 1 (Próxima Ação)

- **Indexação Paralela Multithreaded**: Paralelização do fatiamento (chunking) e geração de vetores semânticos com `ThreadPoolExecutor` para processamento ultra-rápido de PDFs grandes (100 a 200+ páginas), mantendo a barra de progresso honesta.
- **Prompt Universal GGUF & Isolamento de Decisão**: Formatação de instrução neutra em `llm_engine.py` (compatível com Gemma 3, ChatML e Llama 3) para evitar eco de prompt do sistema e isolamento correto da `DECISAO_FINAL:`.

## Implementado


- **Seletor de profissões** (Ferramentas): descreve a ocupação → top-3 da lista
  aceita (formal/informal) com confiança e motivo. Lista 100% editável in-app
  (adicionar, renomear, excluir). Matching por embedding local + boost textual,
  determinístico e offline. **Pendente do usuário:** enviar a lista oficial
  formal/informal para popular (hoje começa vazia).
- **Ajeitar texto** (Ferramentas): botão **Ajeitar** (translitera acentos,
  preserva caixa e pontuação padrão, relata removidos) + **Organizar com IA**
  (exige modelo; verificação de preservação) + copiar + limpar campos.
  OCR de imagens: ver `docs/adr/0001-ocr-imagens.md` (proposta).

## Plano: Normalizador de matrícula (próximo)

1. **Botão Limpar (determinístico, sem IA):** remove caracteres especiais,
   maiúsculas, colapsa espaços, valida formato esperado. Instantâneo + botão
   copiar + antes/depois lado a lado.
2. **Botão Organizar com IA (opcional):** reordena em ordem lógica **sem remover
   nada**. Verificação automática: todos os alfanuméricos da entrada existem na
   saída — se faltar algo, avisa em vez de aceitar calado.
3. Onde mora: seletor de ferramenta no composer da Buscar (GPT-like) +
   espelho em Ferramentas se crescer. Endpoint dedicado reaproveitando o LLM
   local com prompt fixo; sem modelo, o botão desabilita (mesmo padrão do
   switch IA local).

## Plano: Composer GPT-like (`+` na barra de consulta)

- Botão `+` abre menu: Anexar arquivo, Normalizar matrícula, Sugerir profissão,
  (futuro: checklist de conformidade). Seletores pequenos (chips) no lugar de
  telas para tools simples. **Ferramentas fica** para as complexas que pedem
  campo próprio (glossário, profissões, conformidade).

## Plano adiado: Checklist de conformidade (aguardando definição)

Ideia validada como factível. Decisão do usuário: pensar melhor antes de
implementar. Premissas registradas:

- PDFs sempre de texto selecionável (sem OCR).
- Eixos confirmados:
  - **Modalidades:** CCFGTS/PMCMV, CCSPBE, RECURSOS LIVRES, PRÓ-COTISTA.
  - **Subseparações:** PROPONENTE/CÔNJUGE/COMPANHEIRO; enquadramento
    CCFGTS/PMCMV/Pró-Cotista e/ou uso do FGTS; VENDEDOR PF
    (c/ cônjuge/companheiro); VENDEDOR PJ; IMÓVEL NOVO e USADO (separar em 2);
    IMÓVEL NOVO; CONSTRUÇÃO/CONCLUSÃO/AMPLIAÇÃO/MELHORIA/REFORMA e REFORMA com
    garantia de imóvel (separar); INTERVENIENTE QUITANTE (IQ); PORTABILIDADE
    (prospecção); CONVÊNIOS; DEMAIS DOCUMENTOS; EGI (separado).
  - **Em aberto:** financiamento só de terreno (contempla ou checklist à parte?).
- Desenho modular: tabela `checklist_reqs(tipo, modalidade, variante_imovel,
  item, obrigatorio, fonte)` — nada fixo em código por modalidade. Novo PDF →
  ingestão versionada (purge por categoria, padrão atual) + **diff**
  (entrou/saiu/mudou de obrigatório). Parte mecânica **sem IA** (matriz
  modalidade×documento é dado estruturado); IA só para “em qual modalidade me
  enquadro?” e explicações.
- Output proposto: checklist interativa com progresso, citação por item,
  copiar/imprimir, comparador de modalidades.
- **Arquivo sigiloso:** o usuário NÃO envia o PDF. Infra construída com matriz
  fictícia; ingestão real só local via UI (`%LOCALAPPDATA%\Atlas`, gitignored).
  Trava de CI planejada: falhar se PDF/binário aparecer fora de
  `packaging/redist/`.

## Checklist de release (quando aprovar push)

1. `python -m unittest discover -s tests` verde + `git diff --check`.
2. `build_exe.bat` (com Inno) → `dist/Atlas-Setup-<versão>-x64.exe`.
3. Merge `feat/ux-overhaul` → `release/v0.2.0` → tag `vX.Y.Z` → push + GitHub Release.
