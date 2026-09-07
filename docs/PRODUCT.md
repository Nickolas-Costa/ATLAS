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

Hierarquia da experiência: **Encontrar → Entender → Cruzar → Preparar →
Executar externamente.**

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

Search-first (não dashboard-first). Home permite rapidamente: buscar, abrir
documento, encontrar informação, usar ferramenta, perguntar/interpretar.
O **Citation Inspector** (painel lateral de evidências) é capacidade
prioritária. A busca permanece útil mesmo sem IA disponível.

## Privacidade

Local-first: processamento local quando viável; externo só quando
explicitamente permitido; provedor/modelo de IA e embeddings desacoplados;
transparência sobre o que é local ou externo.
