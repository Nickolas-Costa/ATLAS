# Atlas — Produto

> Resumo operacional do produto. Decisões normativas em `DECISIONS.md`
> (source of truth). Visual em `DESIGN.md`. Técnica em `ARCHITECTURE.md`.

## O que é

**Atlas é uma ferramenta de orientação em meio à informação.**

Ferramenta profissional, local-first, para organizar, encontrar, compreender
e relacionar informação de trabalho — sem substituir os sistemas corporativos.
Princípio central:

> **O sistema não substitui os sistemas corporativos.
> Ele reduz o trabalho necessário para usá-los.**

## Evidência de uso e hipótese da Home

O uso frequente do normalizador de matrícula é um sinal útil sobre o dia a dia,
mas não redefine sozinho a proposta do Atlas nem prova que a ferramenta já
resolve bem essa necessidade. A proposta permanece: **organizar, encontrar,
compreender e relacionar informação de trabalho**, com apoio de ferramentas
locais quando elas forem úteis.

A Home deve funcionar como um **hub de tarefas**, não como uma afirmação de
que Matrícula é o produto inteiro nem como um dashboard de métricas. Ela
resume os caminhos existentes, dá destaque à busca documental e oferece
atalhos para a biblioteca, as ferramentas e a normalização de matrícula.
Essa composição torna o escopo do Atlas visível sem esconder nenhuma área.

O normalizador segue acessível como ferramenta de apoio. Seu formato aceito
ainda precisa ser confirmado com exemplos reais aprovados pelo usuário. Até
lá, ele faz limpeza textual determinística, não validação cadastral.

Hierarquia do produto: **Encontrar → Entender → Cruzar → Preparar → Executar
externamente.** Ferramentas locais podem reduzir fricção dentro desses
fluxos, mas não substituem a orientação em meio à informação como propósito.

## Mapa

O **Mapa** é a capacidade principal do app no dia a dia: uma base estruturada
de regras (primeira aplicação: condições de financiamento habitacional CAIXA)
com fonte, data e status por regra, que alimenta consulta (renda, região,
cotista, município → faixa, taxa, limite do imóvel) e materiais
personalizados (Guia de Financiamento Habitacional em PDF). É **informativo**:
não faz análise de crédito nem simulação oficial. Um simulador futuro
reutilizará as mesmas regras. Detalhes em `MAPA.md`.

## Camadas

1. **Conhecimento** — documentos, normativos, manuais, versões, fontes,
   metadados, relações entre documentos.
2. **Inteligência** — busca textual → semântica → híbrida → IA/RAG, sempre com
   respostas apoiadas por fontes. **A IA nunca é a fonte.**
3. **Ferramentas** — pequenas utilidades de produtividade ligadas a
   informação (ex: correspondência de profissão/ocupação, normalização de
   matrícula). Só entram se: resolvem problema real e recorrente, reduzem
   fricção relevante e não transformam o Atlas em outro sistema.
4. **Execução externa** — sistemas corporativos seguem responsáveis pela
   execução. Automação SIOPI/Rauzee pertence ao **OSSYNC**, não ao Atlas.

## Limites (não é)

CRM, ERP, gestão de processos, comissões, financeiro geral, substituto de
SIOPI/Rauzee, plataforma de automação corporativa, chatbot genérico.

## Experiência principal

A Home organiza as capacidades em destinos claros e leva a cada fluxo sem
interpor etapas. O **Mapa** é o destino de maior destaque e tem aba logo após
Início (`DECISIONS §22`). Busca e respostas documentais apoiadas por fontes
continuam centrais; documentos e ferramentas permanecem visíveis. A experiência de
Matrícula mantém entrada e resultado revisáveis, mas não ocupa o lugar da
proposta global do produto.

O **Citation Inspector** permanece importante para respostas documentais,
mas não é o centro de toda sessão. Busca deve continuar útil sem IA.

## Privacidade

Local-first: processamento local quando viável; externo só quando
explicitamente permitido; provedor/modelo de IA e embeddings desacoplados;
transparência sobre o que é local ou externo.
