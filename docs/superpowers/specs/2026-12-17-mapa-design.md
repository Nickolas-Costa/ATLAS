# Mapa — base de regras, consulta e materiais personalizados

> Design aprovado em conversa (2026-12-17). Nome provisório: **Mapa**
> (coerente com a metáfora de orientação/cartografia de `DECISIONS §13`).
> Primeira aplicação: condições de financiamento habitacional CAIXA.

## 1. Intenção

O Atlas hoje é uma central de consulta documental cujas ferramentas ficam "de
canto". O Mapa dá ao app uma função central e diária: uma **base estruturada
de regras** (com fonte, data e status de cada regra) que alimenta **consultas,
tabelas e materiais personalizados** (guias em PDF com identidade CAIXA) e,
futuramente, um **assistente de simulação** que reutiliza as mesmas regras.

Conceito: **uma base de regras → um motor → várias apresentações.**

## 2. Objetivos, não-objetivos, anti-objetivos

**Objetivos (v1)**
1. Entrada própria do Mapa, em destaque na navegação e na Home.
2. Consulta das condições habitacionais (enquadramento por renda, taxa
   normal/reduzida, limite do imóvel conforme classificação municipal).
3. Base de regras versionada, com fonte/data/status por regra.
4. Editor de regras com validação, histórico e restauração do padrão.
5. Seleção de classificação municipal (hierarquia urbana × porte populacional).
6. Gerador do "Guia de Financiamento Habitacional" com pré-visualização.
7. Impressão/PDF A4 paisagem fiel à pré-visualização.

**Não-objetivos (v1)**: outros modelos de material além do guia completo
(arquitetura pronta para eles); simulador de parcelas; sincronização,
contas, servidor remoto; editor gráfico livre; exportação além de PDF.

**Anti-objetivos** (falha mesmo que "funcione"):
- Regras duplicadas na UI ou em mais de um lugar.
- Taxa reduzida digitada à mão quando é derivável.
- Material que apresente regra pendente como confirmada, ou subsídio como garantido.
- Aparência de dashboard genérico/infográfico automático.
- Atrasar a inicialização do Atlas.
- Logo/fontes/manual CAIXA commitados no repositório.

## 3. Restrições (do repositório)

- Stack real: Python stdlib `http.server` + pywebview (WebView2) + HTML/CSS/JS
  vanilla + SQLite. **Não há Tauri.** Sem framework JS, sem dependência nova
  (`DECISIONS §26`, `AGENTS §2`).
- API local: toda rota `/api/*` exige Host + `X-Atlas-Token`; mutações são
  `POST`; erros `{error}` com status (`AGENTS §4`).
- UI: sem `onclick` inline; IDs referenciados precisam existir no HTML
  (`test_ui_syntax`); inits novos em `bootSteps`; acessibilidade e
  `prefers-reduced-motion`.
- Testes `unittest` isolados com `ATLAS_DATA_DIR` temporário.
- Identidade da **aplicação** = Atlas (`DESIGN.md`). Identidade CAIXA **só**
  nos materiais gerados.

## 4. Abordagens consideradas

| | Abordagem | Troca |
|---|---|---|
| A | Motor em Python; UI pede cada resultado ao servidor | Fonte única e testável, mas cada mudança visual faria round-trip |
| B | Motor em JS na UI | Prévia instantânea, mas duplica regras para o simulador e não há runner de testes JS no projeto |
| **C (escolhida)** | **Python decide, UI só desenha**: o servidor resolve um *snapshot* completo (faixas, taxas derivadas, limite aplicável, status) em uma chamada; ajustes puramente visuais (título, blocos) ficam no cliente | Uma fonte de verdade, testável com `unittest`, reutilizável pelo simulador; round-trip só quando muda regra ou seleção |

Escolha do usuário: **C**.

Dentro de C, persistência escolhida: **cada versão do conjunto de regras é um
documento JSON** numa linha do SQLite (histórico, restauração e diff simples;
campo novo não exige migração). Padrão inicial versionado em
`seed_data/mapa/habitacional.json`, legível para revisão.

## 5. Decisões de produto tomadas na conversa

1. **Mapa vira carro-chefe**: aba logo após "Início" e card principal da Home.
   Isso **altera `DECISIONS §22/§23`** (Home search-first) — registrar a
   mudança no DECISIONS com a justificativa (dar função central ao app). A
   busca documental continua na Home e na navegação.
2. **Taxa armazenada = taxa normal (não cotista); cotista = normal − 0,50 p.p.**
   nas faixas elegíveis. Confirmado pelo texto oficial do CCFGTS (17/12/2026):
   Faixa 3 "reduzida de 8,16% para 7,5%" — 8,16% era a não cotista anterior.
   Faixa 4 não tem desconto. (Substitui a leitura intermediária "publicada +
   0,5", descartada.)
3. **Faixa 4 / Classe média começa em R$ 9.600,01.** A segunda subfaixa começa
   em R$ 11.600,01 por decisão do usuário; o texto oficial diz "11,8 mil" —
   registrado em `meta.notes`.
4. **Hierarquia de fontes**: só o **texto oficial** do CCFGTS é `confirmed`.
   Tabela auxiliar, gráficos e guia 2026 entram como `pending`, com a fonte
   citada.
4a. **Vigência por regra**: `meta.effective_status` = `em_vigor` |
   `aguardando_regulamentacao`; o guia exibe esse estado.
5. **Manual da marca CAIXA** é público, mas **não entra no repositório**, nem
   logos/fontes extraídos dele.
6. **Marca do parceiro (TERA CYBER)** aparece no guia, configurável/trocável
   (nome + arquivo de logo + ligar/desligar).
7. PDF via motor de impressão do WebView2 (sem dependência nova).

## 6. Arquitetura

```
seed_data/mapa/habitacional.json   padrão versionado (fonte: materiais 2026/2027)
mapa/                              pacote Python novo, sem dependências
  engine.py     funções puras: enquadrar renda, derivar taxa, limite do imóvel,
                resolver snapshot, validar conjunto de regras
  store.py      persistência SQLite (versões, municípios, materiais salvos)
server.py       rotas /api/mapa/* delegadas a um handler do pacote mapa
ui/js/mapa.js   carregado sob demanda na 1ª abertura da aba (script dinâmico)
ui/css/mapa.css idem; inclui @media print / @page A4 landscape
%LOCALAPPDATA%\Atlas\brand\        logos/fontes fornecidos pelo usuário (fora do git)
```

Camadas pedidas → onde ficam:
- **A. Base de informações**: JSON do conjunto de regras (§7).
- **B. Motor**: `mapa/engine.py` (puro, sem I/O; o simulador futuro importa daqui).
- **C. Apresentação**: `mapa.js` — registro de *templates* `{id, nome, render(snapshot, opções)}`; v1 tem `guia-completo`.
- **D. Persistência/histórico**: `mapa/store.py`.

### Precisão numérica
Valores monetários em **centavos (int)** e taxas em **pontos-base (int, 450 =
4,50%)** no JSON e no motor. Evita erro de ponto flutuante nos limites de
faixa (ex.: R$ 2.160,00 vs 2.160,01). A UI formata `pt-BR`.

## 7. Modelo de dados (conjunto de regras)

Toda entidade folha carrega `meta`:
```json
"meta": {"source": "texto/URL", "date": "AAAA-MM-DD",
         "status": "confirmed | user | pending", "notes": ""}
```
- `confirmed`: confirmada oficialmente (fonte citada).
- `user`: parâmetro configurado pelo usuário.
- `pending`: pendente de confirmação.
Ao salvar um campo alterado no editor, o status passa a `user` salvo se o
usuário marcar explicitamente `confirmed` informando fonte.

Esqueleto (valores ilustrativos):
```json
{
  "schema": 1,
  "domain": "habitacional",
  "label": "Condições habitacionais 2027",
  "effective_from": null,
  "regions": [{"id": "nne", "name": "Norte e Nordeste"},
              {"id": "demais", "name": "Demais regiões"}],
  "programs": [
    {"id": "mcmv", "name": "Minha Casa, Minha Vida",
     "cotista_discount_bps": 50, "meta": {}},
    {"id": "pro_cotista", "name": "Pró-Cotista", "requirements": ["..."], "meta": {}},
    {"id": "sbpe", "name": "SBPE", "relationship": {"simples": [...], "plus": [...]}, "meta": {}}
  ],
  "brackets": [
    {"id": "f1-1", "program": "mcmv", "group": "Faixa 1", "sub": "Sub 1",
     "income_min_cents": 0, "income_max_cents": 216000,
     "rates": {"nne": {"normal_bps": 400}, "demais": {"normal_bps": 425}},
     "cotista_eligible": true,
     "property_limit": {"kind": "urban_matrix"}, "meta": {}},
    {"id": "f3-1", "group": "Faixa 3", "income_min_cents": 500001, "income_max_cents": 760000,
     "property_limit": {"kind": "fixed", "cents": 40000000}, "...": "..."},
    {"id": "f4-1", "group": "Faixa 4", "income_min_cents": 960001, "income_max_cents": 1160000,
     "cotista_eligible": false, "...": "..."}
  ],
  "urban_matrix": {
    "hierarchies": [{"id": "A", "name": "Grande Metrópole Nacional"}, "B", "C", "D"],
    "population_bands": [{"id": "1", "name": "Acima de 750 mil hab."}, "2", "3", "4"],
    "limits_cents": {"A1": 29000000, "...": "...", "D1": null},
    "default_cell": "D4", "applies_to": ["Faixa 1", "Faixa 2"], "meta": {}
  },
  "subsidy": {"income_limit_cents": 400000, "single_person_limit_cents": 305000,
              "guaranteed": false, "meta": {"status": "pending"}},
  "notes": ["..."]
}
```
`rates.<região> = null` significa "não configurado" → o motor devolve status
pendente e o guia mostra "a confirmar", nunca inventa valor.

**Municípios** (tabela própria, não versionada com as regras para que
"restaurar padrão" não apague dados do usuário):
`{id, name, uf, region, hierarchy, population_band, tax_exemption_limit_cents|null, source, date, notes}`.
Classificação é **sempre informada pelo usuário**, nunca inferida da população.
Sem município selecionado, a seleção é manual (hierarquia + porte), padrão D4.
Isenção sem valor → "Consulte a legislação municipal".

**Materiais salvos**: `{id, template, name, options_json, updated_at}` —
título, subtítulo, blocos visíveis, município/região/célula, marca parceira on/off.

### Tabelas SQLite (no `atlas.sqlite`, criadas em `DatabaseManager` init)
- `mapa_rulesets(id PK, domain, version INT, created_at, note, payload TEXT, is_active INT)`
- `mapa_municipalities(...)`, `mapa_materials(...)`

Salvar = nova linha (`version+1`, `is_active=1`, anteriores `0`). Restaurar
padrão = inserir o seed como nova versão. Restaurar versão N = copiar N como
nova versão. Histórico nunca é apagado.

## 8. Motor (`mapa/engine.py`)

Funções puras (entrada: dict do conjunto de regras):
- `find_bracket(rs, income_cents) -> bracket | None` (limites inclusivos;
  acima do teto MCMV → indica SBPE como caminho, sem inventar faixa).
- `rate_for(rs, bracket, region, cotista: bool) -> {normal_bps, reduced_bps|None, applied_bps, status}`;
  `reduced = normal - discount` só se `cotista_eligible`.
- `property_limit(rs, bracket, hierarchy, band) -> {cents|None, cell, status}`.
- `resolve_snapshot(rs, selection) -> dict` — tudo que um template precisa,
  já calculado, com `meta` propagado.
- `validate(rs) -> [ {level: error|warning, path, message} ]`:
  sobreposição de faixas (error), lacuna entre faixas consecutivas do mesmo
  programa (warning — pode ser intencional), taxa negativa (error), desconto
  ≥ taxa (error), desconto em faixa não elegível (error), célula inexistente,
  `default_cell` inválida, renda mín > máx. Save bloqueia em `error`.

Futuro simulador consome `find_bracket`/`rate_for`/`property_limit` (via
import ou `POST /api/mapa/classify`).

## 9. API (`/api/mapa/*`)

GET: `snapshot` (query: region, cell ou municipality_id), `ruleset`
(ativa ou `?version=`), `history`, `municipalities`, `materials`,
`brand/<arquivo>` (allowlist de extensões svg/png/woff2/ttf/otf, sem
traversal, mesmo padrão de `/api/document-file`).
POST: `ruleset/validate`, `ruleset/save` (com `note`), `ruleset/restore-default`,
`ruleset/restore-version`, `classify` ({income, region, cotista, cell}),
`municipalities/{add,update,delete}`, `materials/{save,delete}`.

## 10. Experiência

- **Navegação**: aba "Mapa" após "Início"; Home ganha card principal do Mapa
  (busca permanece). Primeira abertura carrega `mapa.js/css` com skeleton
  estrutural; aberturas seguintes, instantâneas.
- **Sub-áreas do Mapa** (tabs internas): **Consulta** · **Materiais** ·
  **Regras** · **Histórico**.
  - *Consulta*: renda + região + cotista + município/célula → faixa, taxa
    aplicada (normal/reduzida), limite do imóvel, subsídio (como
    "referência, sujeito a condições"), isenção; tabela completa abaixo e
    matriz urbana completa expansível com célula ativa destacada.
  - *Materiais*: lista de materiais salvos + editor estruturado (template,
    título, subtítulo, blocos on/off, município/célula/região, marca parceira)
    com prévia A4 paisagem em tempo real (escalada para caber); botão
    "Imprimir / Salvar PDF".
  - *Regras*: editor por seção (Faixas, Taxas, Matriz urbana, Subsídio,
    Modalidades, Notas), cada campo com valor atual, novo valor, fonte, data,
    status e erros de validação inline; "Salvar versão" pede nota; "Restaurar padrão".
  - *Histórico*: versões com data/nota; ver diff (campo a campo) e restaurar.
- Status visível no app: badge discreto por regra (confirmada / do usuário /
  pendente), sem depender só de cor.
- **Guia gerado**: identidade CAIXA (Azul #0033FF dominante, laranja #FF8A16
  de apoio, paleta expandida do manual, grafismos derivados do "X"
  desenhados em CSS/SVG geométrico próprio; margem interna 5% do menor lado;
  área de proteção e tamanho mínimo do logo respeitados). Fonte Caixa
  Display/Text se presente em `brand/`, senão fallback do sistema. Rodapé
  obrigatório: data de atualização das regras + aviso "material informativo,
  não substitui simulação, análise de crédito ou condições oficiais da CAIXA".
  Regras `pending` aparecem marcadas ("a confirmar").
- **PDF**: a prévia e a impressão usam o mesmo DOM; `@page { size: A4 landscape }`,
  `print-color-adjust: exact`, `break-inside: avoid` nos blocos. v1 usa
  `window.print()` (WebView2 oferece "Salvar como PDF").

## 7.1 Valores do seed (fonte: solicitação do usuário + materiais anexados)

Taxas abaixo = **taxa normal (não cotista)**; cotista = normal − 0,50 p.p.
onde elegível. Renda familiar mensal, limites inclusivos. Status:
C = `confirmed` (texto oficial CCFGTS 17/12/2026), P = `pending`.

| id | Grupo | Renda mín | Renda máx | N/NE | Demais regiões | Cotista | Status | Vigência |
|---|---|---:|---:|---:|---:|---|---|---|
| f1-1 | Faixa 1 | 0,00 | 2.160,00 | 4,00% | 4,25% | sim | P (tabela aux.) | em vigor |
| f1-2 | Faixa 1 | 2.160,01 | 2.850,00 | 4,25% | 4,50% | sim | P | em vigor |
| f1-3 | Faixa 1 | 2.850,01 | 3.200,00 | 4,50% | 4,75% | sim | P | em vigor |
| f2-1 | Faixa 2 | 3.200,01 | 3.500,00 | 4,75% | 5,00% | sim | P (guia 2026 + tabela aux.) | em vigor |
| f2-2 | Faixa 2 | 3.500,01 | 4.000,00 | 5,50% | *não configurado* | sim | P | em vigor |
| f2-3 | Faixa 2 | 4.000,01 | 5.000,00 | 6,50% | 7,00% | sim | P | em vigor |
| f3-1 | Faixa 3 | 5.000,01 | 7.600,00 | 7,50% | 7,50% | sim | **C** (antes 8,16%) | aguardando regulamentação |
| f3-2 | Faixa 3 | 7.600,01 | 9.600,00 | 8,16% | 8,16% | sim | P (inferido, ver §7.3) | em vigor |
| f4-1 | Faixa 4 | 9.600,01 | 11.600,00 | 9,00% | 9,00% | não | **C** (antes 10%) | aguardando regulamentação |
| f4-2 | Faixa 4 | 11.600,01 | 13.000,00 | 10,00% | 10,00% | não | **C** (texto: "11,8 mil") | em vigor |

Taxas de "demais regiões" para F3/F4 = mesma da N/NE (texto oficial não
distingue região), mas `pending` para a dimensão regional.

Acima de R$ 13.000,00: fora do MCMV → SBPE (taxa de referência do guia 2026:
11,38%, `pending`). Faixa de isenção de impostos: **parâmetro municipal**, não fixa.

Matriz urbana (Faixas 1 e 2), em R$ mil. Todas `confirmed` pelo texto
oficial **exceto D3 (240) e D4 (225)**, que só aparecem no gráfico → `pending`
(o texto oficial não cita centros sub-regionais abaixo de 300 mil hab.):

| | 1 (>750 mil) | 2 (300–750 mil) | 3 (100–300 mil) | 4 (<100 mil) |
|---|---:|---:|---:|---:|
| A Grande Metrópole Nacional | 290 | 280 | 260 | 245 |
| B Metrópoles | 280 | 270 | 255 | 240 |
| C Capitais Regionais | 275 | 265 | 250 | 235 |
| D Centros Sub-Regionais | — | 245 | 240 | 225 |

Célula padrão: D4. Limites fixos `pending`: Faixa 3 R$ 400 mil, Faixa 4
R$ 600 mil, Pró-Cotista R$ 500 mil (taxa ref. 8,66%), SBPE sem limite de renda.
Subsídio: até R$ 4.000,00 (família) / R$ 3.050,00 (unipessoal), `pending`,
nunca "garantido". Relacionamento SBPE Simples/Plus e requisitos Pró-Cotista:
textos do guia 2026 (imagem anexada), `pending`.

## 7.2 Conteúdo do Guia (template `guia-completo`)

**Uma página A4 paisagem**, mesma organização funcional do guia 2026:
1. Cabeçalho: logo CAIXA, título, subtítulo (programas), logo parceiro.
2. Tabela principal: modalidade/faixa × enquadramento × limite do imóvel ×
   taxa normal × taxa reduzida (cotista); limite F1/F2 da célula selecionada,
   com rótulo da classificação (ex.: "D4 · Centros Sub-Regionais, < 100 mil hab.").
3. Coluna lateral: SBPE — Relacionamento (Simples / Plus); Pró-Cotista.
4. Faixa inferior: Subsídio · Desconto cotista FGTS · Sem subsídio · Pró-Cotista.
5. Rodapé: data de atualização das regras, município (se houver), isenção
   municipal ou "consulte a legislação municipal", aviso legal.
Cada bloco 2–4 pode ser ocultado no material salvo; 1, 2 e 5 são fixos.

## 7.3 Decisões do construtor (registradas para revisão do usuário)

- **Escopo do editor (v1)**: editar valores, adicionar/remover subfaixas,
  editar células da matriz, parâmetros e textos. Regiões e programas são
  estrutura fixa no v1 (alteráveis no JSON do seed).
- **Atualização do seed em releases futuros**: o payload guarda
  `seed_version`. Ao abrir o Mapa (não na inicialização), se o seed embutido
  for mais novo que o de origem da versão ativa, aparece um aviso "Novas
  regras padrão disponíveis" com diff; aplicar cria nova versão. Nada é
  trocado automaticamente.
- **Marca**: botão "Abrir pasta da marca" (mesmo padrão de
  `/api/open-models-folder`) + nomes de arquivo fixos documentados
  (`caixa-logo.svg|png`, `parceiro-logo.svg|png`, fontes `.woff2/.ttf/.otf`).
  Sem upload pela UI no v1. Sem logo CAIXA: a prévia mostra aviso e o guia
  imprime sem logo (nunca desenha uma imitação).
- **Pró-Cotista/SBPE no motor**: `classify` devolve a faixa MCMV (se houver)
  **e** as modalidades alternativas aplicáveis (Pró-Cotista se cotista;
  SBPE sempre), cada uma com status — contrato pensado para o simulador.
- Pasta da marca fica sob o diretório de dados (`ATLAS_DATA_DIR` nos testes).
- **Faixa 3, 2ª subfaixa (7.600,01–9.600,00) = 8,16% normal / 7,66% cotista**,
  `pending`. Inferência: o texto oficial só reduziu a 1ª subfaixa (de 8,16%);
  7,66% aparece em todos os materiais anteriores, coerente com ser a taxa
  cotista. A tabela auxiliar (7,50%) contradiz e não é fonte confirmada.
- F2-2 nas demais regiões fica não configurado (tabela auxiliar só dá o
  intervalo 5,00%–7,00%); o guia mostra "a confirmar".

## 11. Pendências de dados (não bloqueiam a v1; entram como `pending`)

- Taxas F1/F2 (sem alteração no texto oficial; valores da tabela auxiliar).
- Faixa 3, 2ª subfaixa (inferida 8,16% / 7,66%).
- Limites D3 e D4 da matriz urbana.
- Aplicabilidade do desconto cotista à nova taxa da Faixa 3.
- Limites de Faixa 3 (R$ 400 mil), Faixa 4 (R$ 600 mil), Pró-Cotista
  (R$ 500 mil) e condições SBPE: vêm do guia de 2026, status `pending`.
- Vigência exata do novo conjunto (data de início).

## 12. Testes (ETAPA 5)

`tests/test_mapa_engine.py`: fronteiras de renda (2.160,00 / 2.160,01 /
9.600,00 / 9.600,01 / 13.000,00 / 13.000,01), desconto aplicado em F1–F3 e
ausente em F4, limite por célula (incl. D1 nulo), região não configurada →
pendente, validação (sobreposição, lacuna, negativa, desconto inválido).
`tests/test_mapa_store.py`: salvar/versionar/restaurar sem perder histórico,
municípios sobrevivem a restaurar padrão. `tests/test_server_security.py`:
rotas novas exigem token; `brand/` sem traversal. `test_ui_syntax` cobre
`mapa.js`. Smoke manual: impressão em PDF e app sem rede.

## 13. Documentação (ETAPA 6)

Novo `docs/MAPA.md` (arquitetura do módulo, formato do JSON, como adicionar
template/domínio, como atualizar regras); atualizar `ARCHITECTURE.md`,
`DECISIONS.md` (§22/§23 e Mapa como capacidade central; limite: informativo,
não análise de crédito), `PRODUCT.md`, `AGENTS.md` (mapa do código),
`MANUAL_DE_TESTE.md`, `CHANGELOG.md`, `README.md`.

## 14. Deixado ao construtor

Layout interno das telas dentro do `DESIGN.md`; formato do diff no histórico;
nome exato das funções e do handler; divisão de commits; tratamento visual
exato dos grafismos do guia (dentro das regras do manual).
