# Mapa — Consulta em etapas, regras de enquadramento e nova Home

Data: 2026-12-20 · Branch: `feat/mapa` · Base: v0.6.0 (spec anterior: `2026-12-17-mapa-design.md`)

## Intenção

A Consulta do Mapa pede os dados numa ordem que mistura pessoa e imóvel, e expõe termos técnicos
(hierarquia urbana, porte) logo de cara. A referência é o simulador habitacional oficial da CAIXA,
estudado localmente (pasta `mapa/regras simulador caixa/`, **git-ignorada, nunca versionar**: pode ter
conteúdo com direito autoral). A ideia é seguir a **lógica** dele, *o que elimina → o que limita → resultado*,
com o desenho do Atlas. Nada de layout, texto ou ícones copiados.

O Mapa é a peça principal do app e a base do futuro assistente de simulação. A Home atual é genérica
(selo, lema em três verbos, cinco cartões iguais) e deve ficar mais direta.

## Objetivos

1. Reorganizar a Consulta em **etapas (páginas)**: Perfil → Imóvel → Resultado. Duas configurações:
   **modo** (etapas ou página única) e **prévia** do resultado (ligada ou desligada).
2. Incluir as regras de enquadramento passadas pelo usuário (abaixo) no motor Python, com status
   **"Do usuário"**, e editáveis como as demais.
3. Mostrar regras que não pedem confirmação (vínculo com o município, critérios de imóvel novo) como
   **quadros de destaque**, sem transformá-las em perguntas.
4. Deixar mais fina a faixa azul do rodapé do guia gerado (`.gs-base` / `.gs-foot` em `ui/css/mapa.css`).
5. Refazer a Home com menos "cara de IA".

## Não-objetivos

- Simular parcela, prazo, SAC/PRICE, indexador ou seguradora. Isso é do futuro assistente de simulação.
- Residencial × comercial e os demais objetivos do simulador (terreno, construção, reforma, EGI). O Mapa
  continua sendo de compra de imóvel residencial.
- Dados pessoais (CPF, nascimento, celular). O Atlas não coleta isso.
- Anti-objetivo: o resultado não pode afirmar elegibilidade como garantida. O aviso padrão continua, e
  cada regra nova mostra seu status.

## Regras novas (status "Do usuário", texto do usuário em 20/12/2026)

| # | Regra | Como entra | Efeito |
|---|---|---|---|
| R1 | Possui imóvel na **mesma cidade, cidade vizinha (limítrofe) ou região metropolitana** | Pergunta Sim/Não na etapa Perfil | **Sim** → fora do MCMV e também do Pró-Cotista. Sobra **só o SBPE**. O motivo aparece no resultado. |
| R2 | **Subsídio já recebido** (FGTS/União) a partir da data de corte | Pergunta Sim/Não **só quando o resultado cai no MCMV**, dentro do Resultado | **Sim** → perde o subsídio e **continua no programa** (faixa, taxa e teto se mantêm). |
| R3 | **Vínculo com o município**: imóvel na cidade onde exerce a ocupação principal, ou onde mora há pelo menos 1 ano, ou em cidade limítrofe/região metropolitana | **Quadro de destaque** no Resultado quando há MCMV. Não é pergunta. | Informativo |
| R4 | **Imóvel novo**: ver critérios abaixo | Escolha **Novo / Usado** na etapa Imóvel, com os critérios num quadro de destaque. Não é checklist. | **Usado** → aviso de subsídio possivelmente reduzido e análise de risco da CAIXA mais rigorosa. **Novo** → mostra os critérios como lembrete. |

**R4, critérios de imóvel novo** (fora deles, o imóvel é usado):

- **Situação**, uma destas:
  - na planta, vinculado a empreendimento ou construção financiada pela CAIXA;
  - Habite-se com no máximo 180 dias;
  - Habite-se com mais de 180 dias, mas ainda na carteira da construtora ou incorporadora, nunca morado nem transferido.
- **Requisitos que valem sempre:**
  - matrícula individualizada no Cartório de Registro de Imóveis;
  - nenhum ônus real nem dívida fiscal (a certidão de ônus atualizada é pedida junto com a matrícula);
  - ART inicial de execução registrada e paga antes da emissão do Habite-se (ART de regularização ou de levantamento de obra pronta desenquadra);
  - construtora pessoa jurídica com CNPJ ativo e CNAE 41.20-4-00 como atividade principal ou secundária;
  - nome da construtora na ART inicial (alterações ou ARTs complementares emitidas depois do Habite-se não valem).

**Data de corte de R2:** maio/2005, a data que o simulador oficial mostra. Entra com status **"a confirmar"**
até o usuário confirmar.

Mais regras virão do usuário. O formato de dados abaixo existe para receber regras novas sem mudar a tela.

## Dados (seed `seed_data/mapa/habitacional.json`, seed_version 2 → 3)

Novo bloco `eligibility`:

- `owns_nearby_property`: `{question, excludes: ["mcmv", "pro_cotista"], reason, meta}` (R1)
- `prior_subsidy`: `{question, cutoff_label: "maio/2005", effect: "subsidy_only", reason, meta}` (R2; meta pending)
- `notices`: lista de `{id, title, body, when, meta}`. `when` aceita um de: `"mcmv"`, `"novo"`, `"usado"`.
  Itens: R3 (`when: "mcmv"`), critérios de novo (`when: "novo"`), aviso de usado (`when: "usado"`).

O editor de Regras ganha a seção **"Enquadramento"** com perguntas e quadros: texto editável e status,
como "Notas". Versionamento, histórico, diff e restauração funcionam do mesmo jeito. O aviso de atualização
do padrão (`seed_update`) avisa quem tem dados v2.

## Motor (`mapa/engine.py`): o Python decide

`classify(rs, income_cents, region, cotista, cell, property_value_cents=None, owns_nearby_property=None,
property_condition=None, prior_subsidy=None)`. Os parâmetros novos são opcionais: `None` significa "não
respondido", e o comportamento atual é mantido.

Saída nova:

- `eligibility`: `{"mcmv": bool, "excluded_by": [ids], "reasons": [texto], "status": ...}`. Com R1 = Sim:
  `mcmv: false`, `bracket` continua calculado só para referência (o motivo de exclusão fica visível), as
  alternativas ficam só com o SBPE, e o subsídio não se aplica.
- `subsidy` ganha `lost_by_prior: bool`.
- `ask_prior_subsidy: bool`: verdadeiro quando há MCMV. A tela só mostra a pergunta R2 quando ele é verdadeiro.
- `notices`: quadros já filtrados por `when` (mcmv / novo / usado), com status.

A API `/api/mapa/classify` repassa os campos novos (validação: booleano ou nulo; condição `novo|usado|null`,
qualquer outro valor → 400). `validate()` checa o formato do bloco `eligibility`.

## Consulta: fluxo e tela

**Abas do Mapa:** Consulta · **Tabelas** (nova: tabela completa e matriz urbana, que saem da Consulta) ·
Materiais · Regras · Histórico.

**Indicador de etapas** no topo: `1 Perfil · 2 Imóvel · 3 Resultado`. A etapa concluída ganha ✓. Dá para
clicar numa etapa já visitada. Rodapé com **Voltar**, **Continuar** e **Nova consulta** (limpa tudo).
Como o resultado é recalculado ao vivo, voltar e mudar uma resposta nunca deixa dado velho. Por isso não há
estado "Revisar".

1. **Perfil** (o que elimina e o que define a faixa)
   - Renda familiar bruta mensal (somada), com "Renda considerada" e o parser estrito atual
   - Cotista do FGTS (3 anos ou mais, somando empregos): cartões Sim/Não
   - Possui imóvel na mesma cidade, cidade vizinha ou região metropolitana? Cartões Sim/Não (R1)
   - Cada campo tem uma linha cinza com o **porquê** da pergunta
2. **Imóvel** (o que limita)
   - Município salvo (preenche região e célula), ou região + "Ajustar classificação urbana" recolhível (hierarquia/porte)
   - Novo ou usado: cartões, com o quadro de critérios (R4) abaixo
   - Valor do imóvel (opcional; define SFH/SFI)
3. **Resultado**
   - Manchete do enquadramento (faixa ou "Fora do MCMV: possui imóvel…"), taxas, teto, subsídio, isenção, alternativas/SBPE
   - Pergunta R2, que só aparece com MCMV
   - Quadros de destaque (R3, novo/usado)
   - **Resumo das respostas**, cada item com link para a etapa de origem
   - Atalho "Gerar guia" para Materiais

**Prévia** (configurável, ligada por padrão): no modo etapas, um painel lateral compacto (faixa, taxa
aplicada, teto, elegibilidade) que se atualiza a cada resposta. Abaixo de ~900 px de largura, vira uma faixa
recolhida no topo.

**Página única** (configurável): as três etapas empilhadas como seções numeradas, com o resultado ao lado
(sticky). Com a prévia desligada, o resultado fica no fim.

**Onde ficam as configurações:** em Configurações, numa seção **"Mapa"** com "Consulta em etapas / página
única" e "Mostrar prévia do resultado". Ficam salvas em `localStorage` (`atlas-mapa-mode`, `atlas-mapa-preview`),
no mesmo padrão do tema. O Mapa lê os valores ao montar e escuta mudanças.

## Home (proposta do Claude, para o usuário aprovar)

- Saem o selo "ATLAS · ORIENTAÇÃO…", o lema "Encontre. Entenda. Relacione." e a grade de cinco cartões iguais.
- Entram:
  - **Título curto e funcional** com uma frase que orienta, no espírito do "Não sabe qual escolher? Comece pela…" do simulador, escrita do zero. Ex.: "Atendimento habitacional? Comece pelo Mapa."
  - **O Mapa em destaque largo**, com duas ações: *Nova consulta* (abre a etapa Perfil) e *Tabelas*.
  - **Os outros módulos** (Busca, Documentos, Ferramentas, Matrícula) como **lista compacta**: ícone, nome e uma frase na voz de quem usa ("Tenho uma dúvida sobre norma…"), sem cartões repetidos.
  - A nota de privacidade fica numa linha discreta.
- Segue o `docs/DESIGN.md`: Atlas Blue, sem gradiente decorativo, sem aumentar títulos para parecer moderno, sem ícone de enfeite.

## Abordagens consideradas

- **A. Só etapas**: ordem clara, mas perde o retorno ao vivo.
- **B. Página única com resultado ao vivo**: é o mais barato, mas fica longa com os quadros novos.
- **C. Etapas com prévia lateral**: o mais informativo, mas pesa em telas pequenas.
- **Escolhida pelo usuário:** junção das três. Etapas por padrão, prévia sempre que possível, e configuração para página única e para a prévia.

## Restrições

- A pasta `mapa/regras simulador caixa/` nunca entra no git.
- Arquitetura C: a regra fica no Python e a tela só desenha. Dinheiro em centavos, taxas em bps.
- `mapa.js` continua com carregamento sob demanda. Sem framework e sem dependência nova. Funciona offline.
- Identidade CAIXA só nos documentos gerados. O app segue o Atlas.
- Acessibilidade:
  - cartões Sim/Não como `radiogroup` com teclado;
  - indicador de etapas com `aria-current="step"`;
  - prévia com `aria-live="polite"`.

## Decisões do Claude (depois da leitura do revisor; o usuário pode mudar)

1. **Nenhuma pergunta bloqueia o Continuar.** Com R1 ainda sem resposta (`None`), o motor mantém o resultado
   de hoje. A prévia e o Resultado mostram "Imóvel na região: sem resposta", e o MCMV aparece com a marca
   "a confirmar".
2. **R1 = Sim só muda o resultado da Consulta.** O guia gerado (Materiais) e a aba Tabelas mostram o
   programa em geral e não dependem do cliente. Ficam como estão.
3. **Prévia e Resultado convivem.** No modo etapas com prévia ligada, a etapa Resultado mostra o resultado
   completo e a prévia lateral some nessa etapa, para não duplicar.
4. **R2 fica no mesmo estado das outras respostas.** Volta a `None` quando o resultado deixa de ser MCMV e
   quando se clica em "Nova consulta".
5. **A aba Tabelas mantém o destaque "Faixa da consulta"** e usa a região e a célula da Consulta. O estado é
   compartilhado dentro do mesmo módulo.
6. **Dados v2 sem o bloco `eligibility` continuam funcionando.** O motor e a tela aceitam a ausência: as
   perguntas R1/R2 e os quadros simplesmente não aparecem. O aviso de atualização do padrão (`seed_update`)
   convida a aplicar a v3. Não há fusão automática, para não mexer em regras que o usuário editou.
7. **"Nova consulta" na Home** abre a etapa Perfil com tudo limpo. **"Tabelas"** abre a aba direto.

## Fica a critério de quem implementa

- Divisão interna de `mapa.js`: um `mapa-consulta.js` separado, também sob demanda, se fizer sentido pelo tamanho.
- Textos de ajuda ("porquê") de cada campo, em pt-BR simples.
- Ícones Lucide para os cartões, seguindo o `DESIGN.md`.
- Testes: motor (R1 a R4, `None` mantém o comportamento atual), API (validação), sintaxe/UI (etapas, configurações) e o roteiro manual atualizado.
