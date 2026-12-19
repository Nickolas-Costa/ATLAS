# Atlas — Mapa

> Documentação técnica do módulo Mapa (v0.6.0). Design e justificativas:
> `docs/superpowers/specs/2026-12-17-mapa-design.md`. Decisões de produto:
> `DECISIONS.md §4, §11, §22, §23`.

## 1. Conceito

**Uma base de regras → um motor → várias apresentações** (abordagem C do
design: *Python decide, a UI só desenha*).

```
seed_data/mapa/habitacional.json   padrão versionado (revisável em diff)
mapa/engine.py   funções puras, sem I/O (exceto load_seed); o simulador futuro importa daqui
mapa/store.py    SQLite: versões das regras, municípios, materiais salvos
mapa/api.py      rotas /api/mapa/* (delegadas por server.py)
ui/js/mapa.js    abas Consulta · Materiais · Regras · Histórico (lazy)
ui/js/mapa-guia.js  templates + editor/prévia/impressão de materiais (lazy)
ui/css/mapa.css  estilos do módulo e @media print / @page A4 landscape (lazy)
%LOCALAPPDATA%\Atlas\brand\   logos/fontes do usuário (fora do git)
```

O Mapa é **informativo**: não faz análise de crédito nem simulação oficial.
Nenhuma regra é duplicada na UI: a UI recebe valores já resolvidos
(`snapshot`/`classify`) e só formata (`pt-BR`).

## 2. Formato do JSON (conjunto de regras)

Um conjunto = um documento JSON (uma linha em `mapa_rulesets`). Campo novo não
exige migração. Referência: `seed_data/mapa/habitacional.json`.

| Campo | Significado |
|---|---|
| `schema` | formato do documento (1) |
| `seed_version` | versão do padrão embutido que originou o conteúdo (ver §6) |
| `domain` | `"habitacional"`; um domínio novo é outro seed (§9) |
| `label`, `effective_from` | rótulo; início de vigência (`null` = não definido) |
| `regions[]` | `{id, name}`; hoje `nne` e `demais` (estrutura fixa na v1) |
| `programs[]` | `mcmv` (`cotista_discount_bps`), `pro_cotista` (`rate_bps`, `property_limit_cents`, `requirements`), `sbpe` (`rate_bps`, `relationship`, `regimes`), cada um com `meta` |
| `brackets[]` | faixas de renda do MCMV (abaixo) |
| `urban_matrix` | matriz hierarquia urbana × porte (abaixo) |
| `subsidy` | `income_limit_cents`, `single_person_limit_cents`, `guaranteed` (sempre `false`), `meta` |
| `notes[]` | textos gerais exibidos no app/guia |

**Unidades**: dinheiro em **centavos (int)**; taxas em **pontos-base (int;
450 = 4,50%)**. Nunca float. Limites de renda são **inclusivos**
(`income_min_cents <= renda <= income_max_cents`); a faixa seguinte começa em
`max + 1`.

**Faixa** (`brackets[]`): `id`, `program`, `group` ("Faixa 1".."Faixa 4"),
`sub`, `income_min_cents`, `income_max_cents`, `rates` (`{região: {normal_bps,
status?} | null}`), `cotista_eligible`, `property_limit`
(`{kind:"urban_matrix"}` ou `{kind:"fixed", cents, meta}`), `meta`.

- **`rates.<região> = null` = não configurado**: o motor devolve `normal_bps =
  None` e status `pending`; a UI/guia mostram "a confirmar". Nunca inventar valor.
- A taxa guardada é a **normal (não cotista)**. A cotista é derivada:
  `normal - programs[mcmv].cotista_discount_bps`, só se `cotista_eligible`.
  Nunca digitar a taxa reduzida.
- `urban_matrix`: `hierarchies[]` (A–D), `population_bands[]` (1–4),
  `limits_cents` (`"A1"`..`"D4"`; **`null` = célula inexistente**, ex.: D1),
  `cell_status` (status por célula), `default_cell` (D4), `applies_to`
  (grupos que usam a matriz), `meta`. A célula é sempre escolhida pelo usuário
  (diretamente ou via município), nunca inferida da população.

**`programs[sbpe].regimes`** (enquadramento SFH/SFI; cada regime tem `meta`
próprio): `sfh` = `{property_limit_cents (teto, inclusivo), max_cet_bps,
max_term_months, max_income_commitment_bps, max_ltv_bps, fgts_allowed,
eligible_properties, fgts_rule}`; `sfi` = `{property_limit_cents: null,
unlimited: true, fgts_allowed: false, eligible_properties, fgts_rule}`.
**`unlimited: true` = "sem limite"** (regra informada); `property_limit_cents:
null` sem `unlimited` = não configurado ("a confirmar"). Campos numéricos
`null` = "a confirmar". Conjuntos antigos sem `regimes` continuam válidos (o
SBPE sai sem enquadramento).

**`meta`** (toda entidade folha): `{source, date, status, effective_status, notes}`.

- `status` (**confiança do dado**): `confirmed` (fonte oficial citada), `user`
  (alterado pelo usuário no editor), `pending` (a confirmar).
- `effective_status` (**vigência**): `em_vigor` | `aguardando_regulamentacao`;
  o guia e a UI exibem o estado.
- Status combinados usam o **mais fraco**: `pending < user < confirmed`.

**Municípios** (tabela própria, não versionada com as regras — restaurar
padrão não os apaga): `{id, name, uf, region, hierarchy, population_band,
tax_exemption_limit_cents|null, source, date, notes}`. Isenção `null` →
"consulte a legislação municipal". **Materiais** (`mapa_materials`): `{id,
template, name, options (JSON), updated_at}`; opções do guia: `title`,
`subtitle`, `blocks{relacionamento,pro_cotista,faixa_inferior}`, `region`,
`cell`, `municipalityId`, `partner`.

## 3. Motor (`mapa/engine.py`)

Todas recebem o dict do conjunto de regras (`rs`).

- `load_seed(path=SEED_PATH) -> dict`: lê o seed embutido.
- `find_bracket(rs, income_cents) -> bracket | None`: faixa que contém a renda
  (inclusivo); `None` acima do teto/abaixo de zero (indica SBPE como caminho).
- `rate_for(rs, bracket, region, cotista) -> dict` com as chaves:
  - `normal_bps`: taxa normal (`None` se região não configurada);
  - `cotista_bps`: `normal - desconto`, ou `None` se não elegível/sem taxa;
  - `applied_bps`: `cotista_bps` se `cotista` e há taxa cotista; senão `normal_bps`;
  - `status`: da taxa normal = mais fraco entre `bracket.meta.status` e o
    `status` da região (`pending` se `null`);
  - `cotista_status`: mais fraco entre `status` e `program.meta.status` (o
    desconto tem status próprio); `None` sem taxa cotista;
  - `applied_status`: `cotista_status` se a cotista foi aplicada, senão `status`;
  - `effective_status`: `bracket.meta.effective_status`.
- `property_limit(rs, bracket, cell) -> {cents, cell, label, status}`: `fixed`
  devolve o valor da faixa (`cell=None`); `urban_matrix` devolve a célula
  (`cents=None` e status `pending` se a célula não tem limite). Célula
  inexistente → `ValueError`.
- `cell_label(rs, cell)`: ex. `"D4 · Centros Sub-Regionais · Abaixo de 100 mil hab."`.
- `sbpe_regime(rs, property_value_cents|None) -> {regime, property_limit_cents,
  unlimited, status, fgts_allowed}`: `"sfh"` se valor <= teto do SFH
  (inclusivo; 225000000 → sfh, 225000001 → sfi), senão `"sfi"`. Sem valor (ou
  sem teto configurado): `regime None` e o teto do SFH como referência.
- `classify(rs, income_cents, region, cotista, cell, property_value_cents=None) -> dict`: `bracket`
  (ou `None`), `rate`, `property_limit` (ambos `None` sem faixa), `subsidy`
  (`reference_eligible`, `guaranteed: false`, `status`), `alternatives[]`
  (programas com `rate_bps`: SBPE sempre; Pró-Cotista só se `cotista`; cada um
  com `status`; o SBPE ganha `regime` = `sbpe_regime(...)`, `unlimited` e
  `property_limit_cents` do regime) e `above_mcmv`. É o contrato a consumir
  pelo simulador.
- `resolve_snapshot(rs, region, cell, municipality=None) -> dict`: tudo que a
  tela/templates precisam (linhas com `rate` e `property_limit` resolvidos,
  matriz, programas, subsídio, `tax_exemption`, notas, `issues` de `validate`).
  `updated_at` é preenchido pela API.
- `validate(rs) -> [{level, path, message}]`. **error** (bloqueia salvar):
  sem faixas, id duplicado, renda negativa, mín > máx, sobreposição de faixas
  do mesmo programa, Faixa 4 elegível a cotista, programa inexistente, taxa
  negativa, desconto >= taxa, limite fixo inválido, `default_cell` inexistente,
  limites/valores negativos; SBPE com `regimes`: teto do SFH ausente ou <= 0,
  `max_cet_bps` negativo, `max_ltv_bps`/`max_income_commitment_bps` fora de
  0–10000, `max_term_months` <= 0. **warning**: lacuna de renda entre faixas
  consecutivas (pode ser intencional).
- `mark_user_changes(old, new) -> dict`: devolve cópia de `new` com `meta.status`
  ajustado. Item **editado** (conteúdo próprio diferente, sem contar `meta` e
  sub-objetos com `meta` próprio) cujo status não foi alterado manualmente →
  `user`. Item **novo** (incluindo `meta` aninhados, ex.: limite fixo) → `user`.
  Status `pending` é mantido em itens novos. Células da matriz seguem a mesma
  regra via `cell_status`. Itens não alterados mantêm o status.
- `diff(old, new) -> [{path, old, new}]`: diferença campo a campo; listas com
  `id` são pareadas por id; removidos aparecem com `new: None`.

## 4. Persistência (`mapa/store.py`, `MapaStore`)

Tabelas criadas no `atlas.sqlite` pelo próprio `MapaStore`: `mapa_rulesets`
(`version` autoincremento, `created_at`, `note`, `is_active`, `payload`),
`mapa_municipalities`, `mapa_materials`.

- **Nunca apaga versões.** `save(payload, note)`: aplica `mark_user_changes`
  contra a ativa, valida e insere nova versão ativa (anteriores `is_active=0`).
- `restore_default()` insere o seed como **nova versão**;
  `restore_version(n)` copia a versão `n` como **nova versão**.
- Semeadura preguiçosa: a v1 ("Padrão inicial") é criada no primeiro acesso
  (`active()`), nunca na inicialização do Atlas.
- `seed_update()`: se `seed_version` do seed embutido > a da versão ativa,
  devolve `{seed_version, diff}`; a UI avisa e o usuário decide. Nada é
  trocado automaticamente.
- Validação: `error` -> `MapaValidationError(issues)` (422); estrutura
  malformada (`KeyError/TypeError/...`) é convertida para a mesma exceção;
  há um dry run de `resolve_snapshot`/`classify` antes de gravar.
- Municípios: `upsert_municipality` valida UF (2 letras), região (`nne|demais`),
  hierarquia (A–D), porte (1–4) e limite de isenção (inteiro >= 0 ou `null`).
  `KeyError` (id inexistente) -> 404.

## 5. API (`/api/mapa/*`)

Todas exigem `Host` válido + `X-Atlas-Token` (como o resto de `/api/*`).
`server.py` só tem dois `elif` que delegam a `mapa.api.handle_get/handle_post`
(import tardio). Erros: `{error}`; 400 `ValueError/TypeError` (parâmetro
inválido), 404 item inexistente/endpoint desconhecido, 422
`{error: "Regras inválidas", issues[]}`.

GET:
- `snapshot?region=&cell=&municipality_id=` -> snapshot (município define
  região e célula quando não informadas; padrão `nne` + `default_cell`).
- `ruleset[?version=N]` -> `{version, created_at, note, payload}`.
- `diff?from=N&to=M` -> `{diff[]}`. `history` -> `{history[]}`
  (`version, created_at, note, is_active, seed_version`).
- `seed-update` -> `{update: null | {seed_version, diff}}`.
- `municipalities`, `materials` -> listas.
- `brand-status` -> `{caixa_logo, partner_logo, fonts[]}` (nomes ou `null`).
- `brand?name=ARQ` -> bytes do arquivo da pasta da marca; `name` casa
  `^[a-z0-9-]+\.(svg|png|woff2|ttf|otf)$` e é resolvido dentro de `BRAND_DIR`
  (traversal -> 400; ausente -> 404). Como é usado em `<img>`/`@font-face`, o
  token pode ir em `?token=`.

POST (corpo JSON):
- `ruleset/validate {payload}` -> `{issues[]}`.
- `ruleset/save {payload, note}` -> nova versão (422 se houver `error`).
- `ruleset/restore-default {}` e `ruleset/restore-version {version}` -> nova versão (404 se não existe).
- `classify {income_cents, region, cotista(bool), cell, property_value_cents?}` ->
  ver `engine.classify` (`property_value_cents`: inteiro >= 0 ou `null`; inválido -> 400).
- `municipalities/save {id?, ...}` (sem `id` cria), `municipalities/delete {id}`.
- `materials/save {id?, template, name, options}`, `materials/delete {id}`.
- `brand/open-folder {}` -> cria e abre a pasta da marca no Explorer.

## 6. Atualizar as regras em um release

1. Editar `seed_data/mapa/habitacional.json` (valores, `meta.source/date/status`).
2. **Incrementar `seed_version`** (sem isso nenhum usuário recebe o aviso).
3. Atualizar/ajustar testes (`tests/test_mapa_engine.py`, `test_mapa_store.py`).
4. Registrar no `CHANGELOG.md`.

Usuários existentes veem "Novas regras padrão disponíveis" com diff ao abrir o
Mapa e escolhem aplicar (cria nova versão). Instalações novas partem do seed.

## 7. Carregamento sob demanda e templates

- `ui/js/app.js` (`loadMapaModule`) injeta `css/mapa.css` e `js/mapa.js` na
  primeira abertura da aba Mapa (skeleton estático no HTML; falha mostra erro
  com "Tentar novamente"). Único global: `window.AtlasMapa`.
- `mapa.js` carrega `mapa-guia.js` só ao abrir a aba Materiais. O arquivo
  registra `window.AtlasMapa.templates` e `mountMateriais`.
- **Novo template**: em um arquivo carregado após `mapa.js` (ou em
  `mapa-guia.js`), `window.AtlasMapa.templates["meu-id"] = {name, blocks[],
  render(snapshot, options, brand) -> HTMLElement}`. `render` só desenha o
  snapshot (sem regras próprias); status `pending` deve sair marcado ("a
  confirmar"), subsídio nunca como garantido. O seletor do editor lista as
  chaves do registro; `blocks` define os checkboxes de blocos opcionais. A
  impressão usa o mesmo DOM da prévia (`@page A4 landscape` em `mapa.css`).

## 8. Pasta da marca

`%LOCALAPPDATA%\Atlas\brand` (`config.BRAND_DIR`; `ATLAS_DATA_DIR` nos testes).
Botão "Abrir pasta da marca" na UI. Nomes esperados (minúsculos):
`caixa-logo.svg|png`, `parceiro-logo.svg|png`, fontes `.woff2/.ttf/.otf`
(qualquer nome `[a-z0-9-]`). SVG tem precedência sobre PNG. Sem upload pela UI.
Logo CAIXA ausente: a prévia avisa e o guia imprime sem logo (nunca se desenha
imitação); fonte ausente: fallback do sistema. A marca do parceiro (TERA
CYBER) é ligada/desligada por material e substituível trocando o arquivo.
**Nunca commitar** manual da marca, logos ou fontes.

## 9. Novo domínio

1. Criar `seed_data/mapa/<dominio>.json` com `domain`, `seed_version` e `meta`
   por entidade.
2. `MapaStore` e a API hoje são do domínio habitacional (um seed, uma linha
   ativa); suportar mais de um exige parametrizar `domain` em `mapa_rulesets`
   (coluna ainda inexistente) e nas rotas.
3. Motor: manter funções puras; regras novas entram em `validate` com teste.
4. UI: nova aba/template consumindo o snapshot; sem regra duplicada no JS.

## 10. Proveniência dos dados

Hierarquia de fontes: **só o texto oficial do CCFGTS (reunião extraordinária
de 17/12/2026) é `confirmed`**. Tabela auxiliar, gráficos e guia 2026 entram
como `pending`, com a fonte citada em `meta.source`.

Confirmados: Faixa 3 (1ª subfaixa, 5.000,01–7.600,00) 7,50% (antes 8,16%);
Faixa 4 / Classe Média 9,00% (antes 10%) até 11.600,00 e 10% acima; limites da
matriz urbana, exceto D3 e D4. Premissas de modelagem: taxa guardada =
normal; cotista = normal − 0,50 p.p. (Faixa 4 sem desconto); a Faixa 4 começa
em 9.600,01 e a 2ª subfaixa em 11.600,01 por decisão do usuário (o texto
oficial diz "11,8 mil", registrado em `meta.notes`).

Pendentes (`pending`), por motivo:
- Taxas F1/F2: sem alteração no texto oficial; valores da tabela auxiliar.
- F2-2 em "demais regiões": não configurado (a tabela só dá o intervalo 5%–7%).
- Faixa 3, 2ª subfaixa (7.600,01–9.600,00): 8,16% normal / 7,66% cotista,
  inferida (o texto só reduziu a 1ª subfaixa; a tabela auxiliar diz 7,50% e
  não é fonte confirmada).
- Taxa de "demais regiões" em F3/F4: texto oficial não distingue região.
- Limites D3 (R$ 240 mil) e D4 (R$ 225 mil): só no gráfico; D1 inexistente.
- Aplicabilidade do desconto cotista à nova taxa da Faixa 3.
- Limites fixos F3 (R$ 400 mil), F4 (R$ 600 mil), Pró-Cotista (R$ 500 mil,
  8,66%), SBPE (11,38%, relacionamento Simples/Plus) e subsídio (até
  R$ 4.000,00; R$ 3.050,00 unipessoal): guia de 2026.
- Vigência: F3 1ª subfaixa e F4 1ª subfaixa estão `aguardando_regulamentacao`;
  data de início do conjunto ainda indefinida.

Informados pelo usuário (`user`, fonte "Informado pelo usuário em
19/12/2026", `seed_version` 2): enquadramento SFH/SFI do SBPE — SFH até
R$ 2,25 milhões (subiu de R$ 1,5 milhão em outubro de 2025), custo efetivo
até 12% a.a. (teto do SFH), prazo até 420 meses, parcela até 30% da renda
bruta, cota até 80% (referências do SBPE, variando conforme amortização,
crédito e banco), FGTS só no SFH; SFI sem limite de valor e sem FGTS.

## 11. Simulador futuro

Deve consumir `engine.classify` (import direto ou `POST /api/mapa/classify`) e
`rate_for`, usando `applied_bps`/`applied_status`/`effective_status` e o
`status` de cada resultado para rotular o que não é `confirmed`; não deve
reimplementar enquadramento, derivação de taxa nem limites. `above_mcmv` e
`alternatives` indicam o caminho SBPE/Pró-Cotista. Subsídio é sempre
"referência, sujeito a condições".

## 12. Testes

`tests/test_mapa_engine.py` (fronteiras de renda, desconto, células, status,
validação, `mark_user_changes`, `diff`), `test_mapa_store.py` (versões,
restauração, municípios, materiais), `test_mapa_api.py` (rotas, 400/404/422,
token, traversal da marca). `test_ui_syntax` cobre `mapa.js`/`mapa-guia.js`.
Roteiro manual: `MANUAL_DE_TESTE.md`.
