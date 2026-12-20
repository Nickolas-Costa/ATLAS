# Mapa (v0.6.0) — Roteiro de testes manuais

Objetivo: validar no app instalado o que os testes automáticos não cobrem —
janela real do WebView2, impressão/PDF, uso diário e conferência das regras.
Marque cada item; anote o que divergir (tela, valor esperado, valor visto).

## 0. Preparação
- [ ] Abrir o Atlas instalado. Configurações mostra versão **0.6.0**.
- [ ] A Home abre rápido como antes; o card **Mapa** é o primeiro destino; "Buscar na base" continua lá.
- [ ] Se aparecer **"Novas regras padrão disponíveis"** no Mapa: clique **Ver mudanças**, confira, depois **Aplicar** (traz o SFH/SFI). Aplicar substitui edições de regra que não estejam no padrão — por isso olhe antes.

## 1. Consulta — enquadramento por renda (região Norte e Nordeste, sem cotista)
| Renda | Esperado |
|---|---|
| 2.160,00 | Faixa 1 Sub 1 · 4,00% |
| 2.160,01 | Faixa 1 Sub 2 · 4,25% |
| 3.200,00 | Faixa 1 Sub 3 · 4,50% |
| 3.200,01 | Faixa 2 Sub 1 · 4,75% |
| 5.000,01 | Faixa 3 Sub 1 · 7,50% · "Aguardando regulamentação" |
| 9.600,00 | Faixa 3 Sub 2 · 8,16% · "A confirmar" |
| 9.600,01 | Faixa 4 Sub 1 · 9,00% · "Aguardando regulamentação" |
| 13.000,00 | Faixa 4 Sub 2 · 10,00% |
| 13.000,01 | Fora do MCMV → SBPE (11,38%, "A confirmar") |
- [ ] Todos acima conferem. "Renda considerada: R$ …" mostra exatamente o que você digitou.
- [ ] Entradas inválidas (`1.2.3`, `abc`, `-5`) mostram erro e **não** mostram faixa.

## 2. Consulta — desconto cotista
- [ ] Renda 3.000,00 + **cotista** → normal 4,50% · aplicada **4,00%** (marcada "A confirmar", pois o desconto ainda é pendente).
- [ ] Renda 6.000,00 + cotista → 7,50% → **7,00%**.
- [ ] Renda 10.000,00 + cotista → **9,00%** sem redução ("não se aplica à Faixa 4").
- [ ] Pró-Cotista só aparece nas alternativas quando "cotista" está marcado; não se confunde com o desconto.

## 3. Consulta — região, limite do imóvel e isenção
- [ ] Trocar para **Sul, Sudeste e Centro-Oeste**: Faixa 1 Sub 1 = 4,25%; Faixa 2 Sub 2 mostra **"Não configurada / A confirmar"** (não inventa valor).
- [ ] Faixa 1/2 com **D4** → limite **R$ 225 mil "A confirmar"**; **A1** → R$ 290 mil "Confirmada"; **D1** → não existe ("A confirmar").
- [ ] Faixa 3 → R$ 400 mil; Faixa 4 → R$ 600 mil (ambos "A confirmar").
- [ ] Sem município: isenção diz "consulte a legislação municipal".
- [ ] Matriz completa (expandir): célula ativa destacada com borda + texto "Selecionada".

## 4. Consulta — SBPE SFH/SFI
- [ ] Valor do imóvel **2.250.000,00** → **SFH** (teto 12% CET, 420 meses, parcela 30%, cota 80%, FGTS permitido com condições), badges "Do usuário".
- [ ] **2.250.000,01** → **SFI**, "Sem limite", FGTS não permitido.
- [ ] Sem valor do imóvel → mostra as duas referências (SFH até R$ 2,25 mi; acima SFI).

## 5. Regras (editor)
- [ ] Mudar F1 Sub 1 N/NE para **4,10** → aparece "atual → novo"; salvar pede nota; **Enter** na nota salva.
- [ ] Consulta passa a mostrar 4,10% com badge **"Do usuário"**.
- [ ] Criar sobreposição (ex.: renda mínima da Sub 2 = 2.000,00) → erro na linha e **Salvar bloqueado**.
- [ ] Adicionar subfaixa → nova aparece como "Do usuário"; remover volta ao normal.
- [ ] **Cancelar** no diálogo da nota fecha sem salvar.
- [ ] Municípios: cadastrar um (nome, UF, região, hierarquia, porte, limite de isenção, fonte) → selecionar na Consulta → célula e isenção mudam.
- [ ] **Restaurar padrão** → taxas voltam; o município cadastrado **continua**.

## 6. Histórico
- [ ] Lista mostra as versões com data, nota e "Ativa".
- [ ] "Ver diferenças" mostra caminho → antes → depois em R$ / %.
- [ ] "Restaurar esta versão" numa versão antiga cria uma nova versão (nada some).

## 7. Materiais — Guia CAIXA e PDF (prioridade: só testável na janela real)
- [ ] Sem arquivos na pasta da marca: aviso fora da folha + botão **Abrir pasta da marca** abre `%LOCALAPPDATA%\Atlas\brand`.
- [ ] Copiar logos com nomes em minúsculas: `caixa-logo.svg` (ou `.png`, versão para fundo branco) e `parceiro-logo.svg|png` (TERA CYBER). Reabrir Materiais → logos na folha.
- [ ] (Opcional) fontes Caixa Display/Text como `.woff2/.ttf/.otf` em minúsculas → folha usa a fonte.
- [ ] Prévia: 1 folha paisagem; azul dominante; tabela por faixa; taxa normal × reduzida; "a confirmar" (*) com legenda; "aguardando regulamentação" na F3-1/F4-1; SBPE "SFH até R$ 2,25 mi · acima: SFI (sem limite)"; rodapé com data das regras, célula/município, isenção e o aviso legal.
- [ ] Trocar título, desligar blocos, trocar região/célula/município → prévia atualiza; marca do parceiro on/off.
- [ ] **Imprimir / Salvar PDF** → "Salvar como PDF": sai **1 página A4 paisagem**, com cores, **sem** a interface do app.
- [ ] Depois de imprimir (ou cancelar), a tela do Mapa volta ao normal.
- [ ] Salvar o material, fechar e reabrir o app → material continua na lista.

## 8. Offline e estabilidade
- [ ] Desligar a internet e repetir 1, 5 e 7 → tudo funciona.
- [ ] Usar Busca, Documentos, Ferramentas e Matrícula → continuam como antes.

## 9. Textos para revisar (redação do implementador)
- [ ] Quadro "Sem subsídio" na faixa inferior do guia.
- [ ] "Cotista do FGTS" na linha Pró-Cotista.
- [ ] Notas do SFH/SFI e do Pró-Cotista (ajuste pelo editor, se quiser marcar "Confirmada" com fonte).
