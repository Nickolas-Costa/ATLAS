# Atlas — Product & Engineering Decisions

> **Source of truth:** decisões fundamentais de produto, experiência, arquitetura e limites do Atlas.
>
> Este documento deve ser consultado antes de introduzir novas funcionalidades, padrões visuais, dependências ou mudanças arquiteturais que possam alterar a identidade ou os limites do produto.

**Status:** Em definição
**Versão:** 1.0
**Última atualização:** 2026-12-19

> **Registro de rebrand 2026-09-07 (branch `redesign/atlas-v1.0.0`):**
> produto renomeado `CAIXA RAG` → **Atlas** em código, UI, docs e scripts;
> `DOCS/` → `docs/`; logo vetorial ainda **provisória** (ver `DESIGN.md §32`);
> app desktop leve com Python no back como etapa incremental em direção ao
> alvo Tauri v2 (§7); versionamento SemVer iniciado (`VERSION` + `CHANGELOG.md`).

---

## 1. Propósito

O Atlas é uma ferramenta profissional, local-first, para organizar, encontrar, compreender e relacionar informação de trabalho.

A ideia central é:

> **Atlas é uma ferramenta de orientação em meio à informação.**

Seu objetivo não é substituir os sistemas corporativos utilizados no trabalho, mas reduzir o esforço necessário para utilizá-los.

### Princípio central

> **O sistema não substitui os sistemas corporativos. Ele reduz o trabalho necessário para usá-los.**

---

## 2. Filosofia do produto

O Atlas transforma conhecimento e tarefas operacionais dispersas em ferramentas rápidas, locais e confiáveis para o trabalho diário.

A experiência deve seguir, de forma geral, esta hierarquia:

**Encontrar → Entender → Cruzar → Preparar → Executar externamente**

O Atlas pode ajudar o usuário a encontrar uma norma, compreender um documento, comparar versões, preparar uma informação ou executar uma pequena tarefa de apoio.

A execução nos sistemas corporativos continua fora do Atlas quando o Atlas não for o sistema responsável por essa execução.

---

## 3. O que o Atlas é

O Atlas possui quatro grandes camadas:

### 3.1 Conhecimento

- documentos;
- normativos;
- manuais;
- comunicados;
- procedimentos;
- versões;
- fontes;
- metadados;
- relações entre documentos.

### 3.2 Inteligência

- busca textual;
- busca semântica;
- resumo;
- perguntas sobre documentos;
- comparação;
- interpretação;
- recuperação de informação;
- respostas apoiadas por fontes.

### 3.3 Ferramentas

Pequenas ferramentas de produtividade que resolvam problemas reais, recorrentes e relacionados ao trabalho com informação.

Exemplos já definidos:

- correspondência de profissão/ocupação;
- normalização de matrícula.

Novas ferramentas devem passar pelo filtro:

1. Resolve um problema real de trabalho?
2. É recorrente?
3. Reduz uma fricção relevante?
4. Está relacionada a informação/conhecimento?
5. Pode existir sem transformar o Atlas em outro sistema?

### 3.4 Execução externa

Sistemas corporativos e operacionais continuam sendo responsáveis pelas operações para as quais foram projetados.

---

## 4. Limites do produto

O Atlas **não deve se transformar em**:

- CRM;
- ERP;
- sistema geral de gestão de processos;
- sistema de comissões;
- sistema financeiro geral;
- substituto de SIOPI;
- substituto de Rauzee;
- plataforma geral de automação corporativa;
- chatbot genérico com documentos anexados.

O **Mapa** (§11) é consulta informativa de regras: não é análise de crédito,
simulação oficial nem decisão de enquadramento; sempre apresenta fonte, data e
status (confirmada / do usuário / pendente) e nunca trata subsídio como garantido.

Automação completa de SIOPI/Rauzee permanece no projeto **OSSYNC**, não no Atlas.

O Atlas pode oferecer contexto, consulta, preparação ou pequenas ferramentas auxiliares relacionadas a esses fluxos, mas não deve absorver suas responsabilidades.

---

## 5. Posicionamento da IA

A IA é uma capacidade do Atlas, não sua identidade.

O Atlas deve ser percebido como:

> **uma ferramenta de trabalho que entende documentos**

e não como:

> **um chatbot de IA que possui documentos.**

### Regra fundamental

> **A IA nunca é a fonte.**

A fonte é:

- documento;
- versão;
- página;
- trecho;
- origem;
- data;
- status;
- demais metadados relevantes.

Quando houver resposta gerada por IA, a origem das informações deve ser identificável sempre que tecnicamente possível.

### IA contextual

A IA deve aparecer dentro das tarefas:

- perguntar sobre este documento;
- resumir;
- interpretar;
- comparar versões;
- encontrar relação;
- explicar um trecho.

Evitar transformar a IA em uma área visual separada e dominante sem necessidade.

### Atlas IA

O nome **Atlas IA** permanece como possibilidade para uma capacidade ou área importante, mas ainda não está definido como estrutura definitiva da navegação.

A decisão deve ser revisitada quando a funcionalidade de IA estiver sendo implementada.

---

## 6. Privacidade e processamento

O Atlas deve seguir uma filosofia **local-first**.

Documentos de trabalho potencialmente sensíveis não devem ser enviados automaticamente para serviços externos.

Preferências:

1. processamento local quando viável;
2. serviços externos somente quando explicitamente permitidos/necessários;
3. provedor e modelo de IA desacoplados da aplicação;
4. embeddings desacoplados do fornecedor;
5. transparência sobre quando o processamento é local ou externo.

### Decisão futura necessária

Definir a política exata de configuração para:

- IA local;
- IA externa;
- embeddings;
- dados enviados;
- retenção;
- telemetria.

A implementação não deve presumir um fornecedor único.

---

## 7. Arquitetura — princípios

A arquitetura deve preservar separação clara entre interface, aplicação, processamento e armazenamento.

Direção atualmente definida:

- **Tauri v2** como aplicação desktop;
- **React + TypeScript + Vite** para interface;
- **Rust/Tauri** como núcleo desktop e ponte com recursos nativos;
- **Python sidecar** para processamento de documentos, busca/RAG e tarefas adequadas ao ecossistema Python;
- **SQLite** para armazenamento local;
- indexação e recuperação locais como base inicial.

A arquitetura deve permitir evolução sem obrigar o Atlas a depender de uma única tecnologia de IA.

### Regra de complexidade

> Não adicionar infraestrutura, framework, serviço ou dependência apenas para uma necessidade hipotética.

A complexidade deve ser introduzida quando houver um problema concreto que justifique sua existência.

### Atualização do aplicativo (planejada)

O Atlas deve verificar diariamente, alguns segundos após abrir, se há uma
release estável mais recente no GitHub e baixar/instalar essa versão sem
exigir que a pessoa localize o instalador manualmente. Os artefatos devem ser
autenticados antes da execução. A instalação será por usuário e preservará
`%LOCALAPPDATA%\Atlas`; o app não deve ser encerrado à força no meio de uma
tarefa. O processo detalhado está em `docs/UPDATE_PLAN.md`. **Nada disso está
implementado ainda.**

---

## 8. Busca

A busca é uma das capacidades centrais do Atlas.

A experiência deve ser **search-first**, e não dashboard-first.

A evolução esperada é:

**Busca textual → filtros → busca semântica → recuperação híbrida → IA/RAG**

A busca deve continuar útil mesmo quando nenhuma IA estiver disponível.

### Atlas Search

**Atlas Search** é um nome aprovado como possibilidade para a capacidade de busca, especialmente se ela se tornar uma área/subsistema relevante.

A forma final de apresentação ainda será definida durante a implementação.

---

## 9. Documentos como fonte de verdade

Documentos são entidades centrais do Atlas.

O sistema deve preservar, quando disponível:

- nome;
- tipo;
- origem;
- versão;
- data;
- status;
- conteúdo;
- páginas;
- fonte original;
- histórico;
- relações;
- trechos utilizados em respostas.

O processamento de documentos deve permitir, conforme a necessidade:

**Parsing → Chunking → Embeddings → Indexação/recuperação**

A estratégia exata de chunking, embeddings, banco de índice e versionamento será definida durante a implementação.

---

## 10. Citações e confiança

Citações são parte estrutural da experiência, não apenas um detalhe técnico.

Quando o Atlas apresentar informação derivada de documentos, o usuário deve conseguir compreender:

- de qual documento veio;
- de qual versão;
- de onde no documento;
- qual trecho sustenta a informação;
- quando relevante, a origem e o status.

O **Citation Inspector** é uma capacidade prioritária do Atlas.

Sua função é permitir inspeção rápida da evidência por trás de uma informação ou resposta.

---

## 11. Ferramentas já definidas

### Profissão / Ocupação

Ferramenta para receber uma descrição de profissão/ocupação e auxiliar na correspondência com profissões/ocupações aceitas pela CAIXA.

A base existente é separada entre:

- formal;
- informal.

A implementação poderá utilizar busca local, dados estruturados e/ou IA, conforme a necessidade e as restrições de privacidade.

### Matrícula

Ferramenta para receber texto de matrícula potencialmente corrompido ou com caracteres inadequados, normalizando-o para o formato aceito nos fluxos da CAIXA/SIOPI.

A solução deve priorizar:

- determinismo;
- velocidade;
- cópia rápida;
- previsibilidade.

IA não deve ser usada sem uma justificativa concreta.

**Estado de produto:** o uso frequente relatado para Matrícula informa uma
necessidade diária, mas não muda a proposta ampla do Atlas e não comprova que
a ferramenta já esteja suficientemente boa. Ela continua como ferramenta de
apoio; a Home resume as áreas do produto. O formato aceito continua aberto:
até haver exemplos aprovados, a aplicação não deve chamar a saída de matrícula
válida.

### Mapa

Capacidade de consulta e geração de materiais a partir de uma **base
estruturada de regras** (primeira aplicação: condições de financiamento
habitacional CAIXA). Conceito: uma base de regras → um motor → várias
apresentações (consulta, guia em PDF e, no futuro, simulador).

- **Fonte única**: regras em JSON versionado (`seed_data/mapa/`) + SQLite; o
  motor Python decide e a UI só desenha. Sem regra duplicada na UI.
- **Fonte e status por regra**: só texto oficial citado é `confirmed`; o resto
  é `pending`; edição do usuário vira `user`. Dado pendente nunca aparece como
  confirmado nos materiais.
- **Editável e auditável**: histórico de versões que nunca é apagado;
  restaurar cria nova versão; novas regras padrão em releases só são
  aplicadas pelo usuário.
- **Identidade**: o app segue a identidade Atlas; identidade CAIXA existe só
  nos materiais gerados. Logos, fontes e manual da marca ficam fora do
  repositório (pasta do usuário).
- **Limite**: informativo (§4). Documentação técnica em `docs/MAPA.md`.

---

## 12. Naming

O nome principal do produto é:

# ATLAS

O nome deve permanecer simples.

A possibilidade de nomenclatura:

**Atlas + X**

pode ser usada para capacidades importantes e reconhecíveis.

Exemplos:

- Atlas Search;
- Atlas IA;
- outros nomes futuros.

### Regra

Nem toda ferramenta deve receber um nome próprio.

Um nome derivado só deve existir quando a capacidade tiver importância suficiente para justificar uma identidade própria.

Evitar nomenclatura excessivamente comercial ou artificial, como sucessões desnecessárias de “Pro”, “Prime”, “Smart”, “AI Core”, “Engine” etc.

---

## 13. Identidade visual

A identidade visual deve transmitir:

**precisão + contenção + profundidade + descoberta + confiança**

O Atlas deve parecer:

- moderno;
- sofisticado;
- tecnológico;
- profissional;
- confiável;
- curioso/explorável.

Mas não deve parecer:

- futurista exagerado;
- “startup de IA” genérica;
- dashboard corporativo genérico;
- produto experimental;
- ferramenta excessivamente chamativa.

### Metáfora visual

A identidade pode se inspirar em:

- orientação;
- cartografia;
- coordenadas;
- relações;
- camadas;
- estrutura espacial.

Não transformar essas referências em ilustrações literais.

### Logo

Direção atual:

- abstrata;
- reconhecível sem o nome;
- relacionada conceitualmente a orientação/estrutura;
- sem globo literal;
- sem bússola literal;
- sem mapa literal;
- sem símbolo genérico de IA;
- sem cérebro;
- sem circuito;
- sem estrela AI;
- sem infinito genérico.

**O desenho definitivo do logo ainda não está decidido.**

---

## 14. Linguagem visual

O Atlas deve possuir uma única linguagem visual coerente.

### Princípio

> **Uma decisão visual nunca deve ser tomada isoladamente.**

Cores, ícones, tipografia, bordas, superfícies, movimento e marca devem parecer parte do mesmo sistema.

### Evitar

- AI gradients;
- neon;
- glow excessivo;
- glassmorphism dominante;
- partículas;
- hologramas;
- excesso de blur;
- cards para tudo;
- bordas em todos os elementos;
- sombras em todos os elementos;
- títulos gigantes;
- ícones visualmente pesados;
- mistura de famílias de ícones;
- animação em tudo;
- “AI magic” visual;
- elementos decorativos sem função.

---

## 15. Direção de cores

Direção inicial:

### Dark-first

Base escura, neutra e sofisticada.

Cores iniciais de referência:

```text
Background       #0E1114
Surface          #15191D
Surface Raised   #1B2025
Surface Strong   #22282F

Text Primary     #F2F4F5
Text Secondary   #B4BAC2
Text Muted       #7D858F
Text Disabled    #565D66

Atlas Blue       #4C8DFF

Success          #45B982
Warning          #D9A441
Danger           #D85C5C
Info             #5B9CF6
```

Esses valores são **direção inicial**, não contrato final. Devem ser validados visualmente e por acessibilidade durante a criação do Design System.

### Regra

Azul Atlas é destaque de marca e interação.

Não criar uma cor exclusiva de “IA”.

IA utiliza a linguagem cromática do próprio Atlas.

---

## 16. Tipografia

Direção inicial:

**Inter**

Pesos principais:

- 400 Regular;
- 500 Medium;
- 600 Semibold.

Evitar multiplicação desnecessária de pesos e famílias.

A escala tipográfica definitiva será definida no `DESIGN.md`.

---

## 17. Ícones

A interface deve utilizar uma única linguagem de ícones.

Direção inicial:

**Lucide / outline**

Características desejadas:

- traço consistente;
- visual leve;
- geometria limpa;
- boa legibilidade em tamanhos pequenos;
- sem aparência “gorda”.

Não misturar famílias de ícones sem uma justificativa explícita.

A família definitiva e eventuais ícones proprietários ainda precisam ser validados na implementação visual.

---

## 18. Superfícies, bordas e profundidade

O Atlas utiliza profundidade principalmente por **diferença de superfícies**, não por sombras.

Bordas são estruturais, não decoração.

Raio inicial:

```text
6px
8px
12px
16px
9999px
```

A maioria dos componentes deve usar poucos níveis consistentes.

Sombras devem ser discretas e utilizadas apenas quando ajudam a comunicar elevação.

---

## 19. Motion

Movimento existe para comunicar mudança, não para decorar.

### Frequência

Quanto mais frequente a ação, menor deve ser o movimento.

### Direção

- ações repetitivas: instantâneas ou quase instantâneas;
- pequenas transições: ~120–180ms;
- drawers/modais/painéis: ~180–250ms;
- processos importantes: podem chegar a ~400ms quando houver benefício.

### Evitar

- pulse infinito;
- hover-scale universal;
- stagger de listas;
- springs exagerados;
- animação de montagem em elementos estáticos;
- fade-in de tudo;
- animações em ações de teclado/frequentes.

`prefers-reduced-motion` deve ser respeitado.

---

## 20. Estados de interface

Componentes e operações devem possuir estados previsíveis quando aplicável:

- default;
- hover;
- focus;
- active;
- disabled;
- loading;
- success;
- warning;
- error;
- empty;
- processing.

Toda operação assíncrona relevante deve fornecer feedback adequado.

Isso não significa animar tudo.

---

## 21. Acessibilidade

Acessibilidade é requisito estrutural.

Prioridades:

- navegação por teclado;
- foco visível;
- contraste adequado;
- labels acessíveis;
- ordem de tabulação coerente;
- áreas de interação adequadas;
- `aria-*` quando necessário;
- suporte a `prefers-reduced-motion`;
- informação não depender somente de cor.

---

## 22. Home e experiência principal

A Home é um **hub compacto de tarefas**, que representa a proposta completa
do Atlas: encontrar, compreender e relacionar informação de trabalho. Deve
resumir e abrir diretamente:

1. Busca e respostas documentais com fontes, em posição de destaque;
2. Biblioteca de documentos;
3. Ferramentas locais, incluindo Matrícula;
4. atalhos úteis sem métricas ou painéis administrativos.

**Revisão (2026-12-19, Mapa):** a Home continua sendo o hub, mas o **Mapa passa
a ser a capacidade principal**, com o card de maior destaque. Justificativa do
usuário: dar ao app uma função central e diária — as ferramentas estavam "de
canto" no modelo anterior. A busca documental permanece na Home (entrada de
busca mantida) e na navegação; deixa de ser o único destaque. Isto substitui a
lista acima na parte de "busca em posição de destaque": o destaque passa a ser
do Mapa, e a Busca continua visível e útil sem IA.

O relato de uso frequente do normalizador ajuda a priorizar sua qualidade, mas
não transforma Matrícula na identidade ou na Home do produto. O normalizador
deve continuar acessível por Ferramentas e pela Home. Não afirmar validade
cadastral sem formato e casos de teste aprovados.

---

## 23. Navegação

Navegação atual:

```text
Início
Mapa
Buscar
Documentos
Ferramentas
Matrícula
Configurações
Auditoria
```

A aba **Mapa** vem logo após Início (§22, revisão 2026-12-19). A Home é a
primeira entrada e funciona como hub; Recentes permanece ligado ao
contexto de consulta. A navegação deve continuar simples e manter as
capacidades do Atlas visíveis, sem fazer uma ferramenta isolada parecer o
produto inteiro.

---

## 24. Performance

O Atlas é uma ferramenta de trabalho.

Portanto:

- ações frequentes devem responder rapidamente;
- busca deve ser rápida;
- listas grandes devem ser tratadas com estratégias apropriadas;
- lazy loading deve ser usado quando houver benefício real;
- skeleton deve representar estrutura quando uma operação realmente demora;
- importação/indexação deve mostrar progresso quando necessário.

### Regra

> **Feedback apropriado para cada operação; não animação para cada elemento.**

---

## 25. Desenvolvimento incremental

O Atlas não deve ser construído inteiro de uma vez.

A implementação deve seguir incrementos pequenos e verificáveis.

Direção atual:

1. fundação técnica;
2. shell/interface base;
3. Design System inicial;
4. biblioteca de documentos;
5. busca textual;
6. versões/fontes/citações;
7. ferramentas;
8. busca semântica;
9. IA/RAG;
10. Citation Inspector avançado.

A ordem poderá mudar quando uma decisão técnica justificar, mas cada etapa deve produzir uma parte funcional e testável.

---

## 26. Regra de dependências

Não adicionar:

- framework;
- biblioteca;
- serviço;
- banco;
- infraestrutura;
- provedor externo;

sem uma necessidade concreta.

Antes de adicionar uma dependência, perguntar:

1. Qual problema ela resolve?
2. Existe solução já presente no projeto?
3. Qual o custo de manutenção?
4. Ela cria acoplamento desnecessário?
5. Ela é necessária agora ou apenas para uma hipótese futura?

---

## 27. Compatibilidade com outros projetos

O Atlas pode compartilhar aprendizados, padrões técnicos e experiência de desenvolvimento com outros projetos, mas não deve absorver suas responsabilidades.

### OSSYNC

Responsável por automações operacionais, especialmente fluxos SIOPI/Rauzee.

### CONTRACTO

Mantém sua própria filosofia, identidade e escopo.

### Atlas

Responsável por conhecimento, informação, busca, compreensão e pequenas ferramentas relacionadas.

A integração entre projetos pode existir quando houver benefício claro, mas cada projeto preserva sua própria filosofia.

---

## 28. Documentação como parte do projeto

Esta documentação deve permanecer versionada junto do código.

Arquivos esperados:

```text
README.md
docs/
├── PRODUCT.md
├── DESIGN.md
├── ARCHITECTURE.md
└── DECISIONS.md
```

ADRs adicionais podem ser criados para decisões arquiteturais importantes que mereçam histórico próprio.

Documentação não deve ser criada apenas para parecer completa. Deve existir para preservar decisões e reduzir ambiguidade.

---

## 29. Regras para agentes de IA

Agentes de IA que alterarem o Atlas devem:

1. entender o propósito e os limites do produto;
2. consultar esta documentação antes de decisões relevantes;
3. preservar a linguagem visual existente;
4. não introduzir padrões de AI Slop;
5. não adicionar dependências sem justificativa;
6. não mover responsabilidades de outro sistema para o Atlas sem decisão explícita;
7. não transformar IA em identidade visual do produto;
8. preferir soluções simples e consistentes;
9. registrar decisões arquiteturais relevantes;
10. atualizar a documentação quando uma decisão fundamental mudar.

Um futuro `AGENTS.md` poderá transformar essas regras em instruções operacionais específicas para agentes de desenvolvimento.

---

# 30. Decisões ainda abertas

As seguintes decisões **não estão fechadas** e não devem ser inventadas pelo implementador:

### Produto e validação
- público e contexto de trabalho prioritários;
- quais tarefas recorrentes, além de matrícula, merecem espaço de primeiro nível;
- exemplos aprovados de entrada/saída e regra de validade da matrícula;
- critérios observáveis para considerar o normalizador confiável e útil;
- se o Atlas deve continuar como caixa de ferramentas ou assumir um escopo mais estreito.

### Identidade
- símbolo definitivo do logo;
- construção geométrica do símbolo;
- versão final da paleta;
- cor exata de destaque após testes;
- identidade visual para materiais externos.

### Design System
- escala tipográfica definitiva;
- tokens completos;
- sombras finais;
- densidades;
- componentes definitivos;
- estados detalhados;
- família final de ícones;
- regras completas de ilustração.

### IA
- modelo local;
- provedores externos suportados;
- estratégia de embeddings;
- modelo de reranking;
- política final de envio externo;
- experiência definitiva do Atlas IA.

### Busca
- engine de busca;
- estratégia final de indexação;
- filtros definitivos;
- ranking;
- estratégia híbrida.

### Documentos
- formatos suportados inicialmente;
- pipeline definitivo;
- estratégia de versionamento;
- política de documentos substituídos;
- armazenamento físico dos arquivos.

### Arquitetura
- protocolo detalhado Tauri ↔ Python;
- estrutura final do sidecar;
- estratégia de atualização;
- logging;
- telemetria;
- backup/importação/exportação;
- sincronização futura.

**Quando uma dessas decisões for tomada, ela deve ser registrada aqui ou em um ADR quando possuir relevância arquitetural suficiente.**

---

# 31. Critério final de decisão

Quando houver dúvida entre duas soluções, priorizar nesta ordem:

1. **Clareza para o usuário**
2. **Confiabilidade**
3. **Simplicidade**
4. **Coerência com o Atlas**
5. **Privacidade**
6. **Performance**
7. **Manutenibilidade**
8. **Flexibilidade futura**
9. **Estética**

Estética é importante, mas não deve vencer clareza ou confiabilidade.

---

## 32. Frase-resumo

> **Atlas é um espaço de orientação em meio à informação: encontra, entende, relaciona e prepara o conhecimento para o trabalho, sem substituir os sistemas responsáveis pela execução.**
