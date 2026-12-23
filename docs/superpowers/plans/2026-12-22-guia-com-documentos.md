# Guia com documentos necessários — plano pronto para executar

> Para quem for executar: siga as tarefas em ordem; cada uma termina com teste e commit.
> Status: **planejado, não iniciado** (pedido de 22/12/2026).

**Objetivo:** o Guia de Financiamento gerado em Mapa → Materiais ganha uma segunda folha A4
com os documentos dos programas que se aplicam ao cliente, com caixas para marcar à mão.

**Arquitetura:** os itens vêm de `GET /api/checklists` (já existe; lê o checklist vinculado na
Biblioteca em tempo de execução). O guia só desenha. Nada do texto dos checklists é salvo no
material (`/api/mapa/materials` guarda só opções), no repositório ou nos testes reais.

**Arquivos:** `ui/js/mapa-guia.js` (bloco, render, impressão), `ui/js/mapa.js` (contexto),
`ui/css/mapa.css` (folha de documentos e quebra de página), `tests/test_ui_syntax.py`.

## Decisões já tomadas

1. **Bloco opcional**, não template novo: `documentos` em `DEFAULT_OPTIONS.blocks`, desligado
   por padrão, com caixa "Documentos necessários (2ª folha)" junto dos outros blocos.
2. **Quais programas:** os da última Consulta (`applicablePrograms()` do mapa.js). Sem consulta,
   mostra um seletor com os quatro programas (MCMV, Pró-Cotista, SBPE, Real Fácil/EGI).
3. **Conteúdo da folha:** mesmo cabeçalho do guia (título "Documentos necessários" + nome do
   cliente do checklist beta, se houver), grupos e itens com `☐` desenhado em CSS (não glifo),
   "(se aplicável)" nos condicionais, rodapé com fonte e versão do checklist. Itens já marcados
   no checklist beta saem como "entregue" (opção "só pendentes", ligada por padrão).
4. **Mais de uma folha:** `renderGuia` passa a devolver um `DocumentFragment` com uma ou duas
   `article.mapa-sheet`; a prévia empilha as folhas; a impressão troca `break-after: avoid` por
   `break-after: page` entre folhas.
5. **Excesso de itens:** se não couber numa folha, quebra em colunas (CSS `columns: 2`) antes
   de criar uma terceira folha; acima de ~90 itens, avisa na prévia que o checklist está longo.

## Tarefas

### 1. Contexto de checklists para os Materiais
- `mapa.js`: o `ctx` passado a `mountMateriais` ganha `getChecklists()` (Promise com
  `/api/checklists`, cacheada até a próxima visita à aba) e `getApplicablePrograms()`.
- Teste: `test_ui_syntax` confirma as duas chaves no objeto `ctx`.

### 2. Bloco e render da 2ª folha
- `mapa-guia.js`: `DEFAULT_OPTIONS.blocks.documentos = false`; `TEMPLATES["guia-completo"].blocks`
  inclui `"documentos"`; função `docsSheet(checklists, programs, state)` que monta a folha.
- `renderGuia(snapshot, options, brand, extras)` — `extras = { checklists, programs, ckState }`.
- Teste (node, como `test_datas_e_leitor`): com checklist fictício de 2 grupos, `renderGuia`
  com o bloco ligado gera 2 `.mapa-sheet`; desligado, 1; itens marcados somem com "só pendentes".

### 3. Prévia e impressão de várias folhas
- Prévia: escala cada folha como hoje; `printSheet` move todas as folhas para o host.
- `mapa.css`: `.mapa-print-host .mapa-sheet + .mapa-sheet { break-before: page; }`.
- Verificação manual: imprimir em PDF no app instalado → 2 páginas A4 paisagem, sem folha em branco.

### 4. Documentação
- `docs/MAPA.md` (Materiais), `CHANGELOG.md`, backlog.

## Fora deste plano
- Enviar o guia por e-mail/WhatsApp; salvar o PDF automaticamente.
- Simulador (parcela, prazo, SAC/PRICE): continua no backlog como próxima grande função.
