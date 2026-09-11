> **ARQUIVADO — SUBSTITUÍDO (2026-09-07, branch `redesign/atlas-v1.0.0`).**
> Este plano (`Cognitus`, Mica/Acrylic, telemetria cloud, motion decorativo)
> conflita com as decisões do Atlas e **não deve ser seguido**.
> Source of truth: `docs/DECISIONS.md` + `docs/DESIGN.md`.
> Mantido aqui apenas como histórico.
>
> ---

# Transformação Arquitetural: Transição para App Windows Nativo Tauri v2, Motion Design, Observabilidade & Qualidade

## Visão Geral do Projeto

Este plano estabelece a reformulação completa do sistema **CAIXA RAG & Assistente de Decisões Normativas**, transformando-o de um protótipo web servido via navegador local para uma **aplicação desktop Windows nativa de alta performance**, com identidade de marca imponente, padrões de engenharia bancária de missão crítica, observabilidade enterprise e um sistema de movimento e micro-interações fundamentado nos princípios de **Emil Kowalski**, **Jakub Krehel** e **Jhey Tompkins** (*kylezantos/design-motion-principles*).

---

## 1. Naming, Branding & Identidade Visual

### 1.1 Proposta de Nomes (Alinhados com "Ossync" e "Contracto")

A linha de produtos estabelecida ("Ossync", "Contracto") adota nomes de raiz forte, sintéticos, corporativos e imponentes, mesclando raízes latinas/anglo com sufixos tecnológicos precisos:

1. **`Cognitus`** ⭐ *(Recomendado Principal)*:
   - **Etimologia**: Do latim *cognitus* (conhecido, examinado, certificado juridicamente).
   - **Posicionamento**: Soa definitivo, institucional e imponente. Transmite segurança de conformidade bancária e autoridade analítica. Encaixa com perfeição na família: *Ossync*, *Contracto*, *Cognitus*.
2. **`Certifio`**:
   - **Etimologia**: Fusão de *Certificação* + *Ratio* + *Fluxo*.
   - **Posicionamento**: Foco na validação imediata de decisões e conformidade normativa contra erros operacionais.
3. **`Normasync`**:
   - **Etimologia**: Norma + Sincronismo atômico.
   - **Posicionamento**: Rima direta com *Ossync*, enfatizando o motor de sobreposição de versões e atualização em 1-clique.
4. **`Custos`**:
   - **Etimologia**: Do latim *custos* (guardião, sentinela, custodiante).
   - **Posicionamento**: Protege o servidor público de penalidades de auditoria ao blindar pareceres contra informações revogadas.

---

### 1.2 Anatomia do Logo & Sistema de Ícones (Baseado no Ícone Fornecido)

A imagem fornecida apresenta um **squircle moderno** com corte geométrico negativo formando a letra **"C"** (Caixa, Conformidade, Cognição, Confiança):

```
┌────────────────────────────────────────┐
│  GEOMETRIA & PALETA DO LOGO COGNITUS   │
│                                        │
│     ╭─────────────╮                    │
│    │  ╭─────────╮  │  Azul Elétrico    │
│    │  │ ┌─────┐ │  │  #0080FF          │
│    │  │ │     │ │  │                   │
│    │  │ └─────┘ │  │  Azul Caixa       │
│    │  ╰─────────┴──┼── #005CA9         │
│    │               │  Azul Noturno     │
│     ╰──────────────╯  #003366          │
└────────────────────────────────────────┘
```

#### Especificações Vetoriais e Tokens:
- **Forma Primária**: Superelipse (Squircle, `rx="28%"`), transmitindo a solidez do Windows 11 Fluent Design e macOS icon standards.
- **Gradiente Dinâmico**:
  - `Gradient Stop 0%`: `#0091FF` (Cyan Elétrico vibrante)
  - `Gradient Stop 50%`: `#0066FF` (Cobalto Tecnológico)
  - `Gradient Stop 100%`: `#0047BA` (Azul Caixa Institucional Profundo)
  - `Accent Shadow`: `#002D80` com desfoque de oclusão de 8px a 90°.
- **Núcleo Negativo**: Quadrado de cantos arredondados (`rx="22%"`) em Branco Puro (`#FFFFFF`), gerando contraste WCAG AAA e corte lateral direito criando a abertura do **C**.
- **Conjunto de Ícones Tauri Windows**:
  - `app-icon.ico` (multi-resolução: 16x16, 24x24, 32x32, 48x48, 64x64, 128x128, 256x256)
  - `icon.png` (512x512 PNG com alpha)
  - `Square310x310Logo.png`, `Square150x150Logo.png`, `Square44x44Logo.png` (Tiles Windows nativos)

---

## 2. System Design do Cognitus

### 2.1 Diagrama de Arquitetura em Camadas (Mermaid)

```mermaid
graph TB
    subgraph WindowsClient ["Windows 11 / 10 Client Native Shell (Tauri v2)"]
        subgraph UI ["Modern Presentation Layer (React + Vite + TypeScript)"]
            AppWindow["Frameless Fluent Window (Mica/Acrylic)"]
            MotionEngine["Motion Principles Engine (Kowalski/Krehel)"]
            ChatView["Split-Screen Decision Workspace"]
            AuditInspector["Real-time Citation Inspector"]
            UploadDropzone["1-Click Ingest & Supersede Manager"]
            GlobalSearch["Instant Search (Google dos Normativos)"]
        end

        subgraph TauriCore ["Tauri v2 Rust Core Layer"]
            IPC["Tauri IPC Command Router"]
            WindowMgr["Native Window & Tray Controller"]
            SecSandbox["Air-Gap Security & Capability Boundary"]
            SidecarMgr["Child Process / Sidecar Supervisor"]
            NativeFS["Native Drag & Drop / File System Dialogs"]
        end
    end

    subgraph SidecarService ["Python Embedded Engine (Sidecar 100% Offline)"]
        FastAPI["Fast Local UDS / Loopback Server (127.0.0.1)"]
        AuthInterceptor["Zero-Trust Token Interceptor (IPC Key)"]
        
        subgraph RAGCore ["RAG & Decision Pipeline"]
            ParserFactory["Parser Factory (PDF, RTF, DOCX, XLSX, ZIP)"]
            Chunker["Semantic & Table Chunker"]
            Retriever["Hybrid Retriever (BM25 + Dense + Glossary Expansion)"]
            VersioningEngine["Atomic Superseding & Catalog Engine"]
            LLMEngine["Local Inference Engine (GGUF / Extractive)"]
        end

        subgraph StorageLayer ["Local Persistence (AppData/Cognitus)"]
            SQLiteDB[("SQLite 3 (WAL Mode: Audit, Chats, Catalog)")]
            VectorIndex[("Local Vector Store (FAISS / HNSW Dense Index)")]
            DocsStore[("Encrypted File Vault (Documents / Archived)")]
        end
    end

    subgraph QualityObs ["Enterprise Quality & Observability Matrix"]
        OTel["OpenTelemetry Collector & Spans"]
        Sentry["Sentry Native + JS SDK (PII Scrubbed)"]
        APM["Datadog / NewRelic APM Agent"]
        BiomeEngine["Biome Lint & Formatter"]
        ArchContract["Arch-Contract & Knip Dependency Checker"]
        TestMatrix["Vitest + Pytest + Playwright E2E + Stryker"]
    end

    AppWindow --> IPC
    MotionEngine --> UI
    IPC --> SidecarMgr
    SidecarMgr --> FastAPI
    FastAPI --> AuthInterceptor
    AuthInterceptor --> RAGCore
    RAGCore --> StorageLayer
    TauriCore --> QualityObs
    SidecarService --> QualityObs
```

### 2.2 Fluxo de Execução e Ciclo de Vida do App

1. **Inicialização do App**:
   - Tauri v2 inicializa o runtime nativo Rust, configura a janela frameless com suporte a Mica/Acrylic e decorações nativas.
   - O `SidecarSupervisor` no Rust gera uma chave efêmera de sessão criptográfica (`IPC_TOKEN`), inicia o backend Python em background (sem janela CMD visível) e aguarda o healthcheck local via stdio / loopback restrito.
2. **Execução de Consultas RAG**:
   - A UI dispara comandos tipados via `invoke('ask_normativo', { question, sessionId, filterCategory })`.
   - O comando Rust valida os parâmetros, propaga o span OpenTelemetry com trace context e despacha para o Sidecar.
   - O motor de busca híbrida recupera os trechos mais relevantes do banco vetorial ativo (ignorando sumariamente documentos com tag `SUPERSEDED`).
   - O modelo gera a decisão estruturada no padrão institucional da Caixa, calculando as métricas de latência e citações.
3. **Auditoria & Segurança**:
   - Todo parecer é selado com timestamp UTC local, hash SHA-256 dos trechos citados e gravado na base relacional SQLite local com modo WAL (Write-Ahead Logging).

---

## 3. Arquitetura Tauri v2 para Windows

### 3.1 Estrutura de Diretórios Tauri v2

```text
caixa-rag-assistant/  (Novo: cognitus/)
├── src-tauri/                       # Backend Nativo Rust (Tauri v2)
│   ├── Cargo.toml                   # Dependências Rust (tauri, tauri-plugin-shell, etc.)
│   ├── tauri.conf.json              # Configurações do app Windows, bundle, ícones
│   ├── capabilities/
│   │   └── default.json             # Permissões estritas de IPC e arquivos (Air-Gap)
│   ├── src/
│   │   ├── main.rs                  # Ponto de entrada nativo
│   │   ├── lib.rs                   # Registro de plugins e comandos
│   │   ├── commands/                # Comandos IPC (rag, catalog, sessions, window)
│   │   ├── sidecar.rs               # Gestão do ciclo de vida do motor Python
│   │   └── tray.rs                  # Bandeja do sistema Windows
│   └── icons/                       # Ícones em todas as resoluções
├── frontend/                        # Frontend Reativo Moderno
│   ├── package.json                 # Scripts Biome, Vitest, Playwright, Tauri
│   ├── biome.json                   # Configuração de lint e formatação ultra-rápida
│   ├── vite.config.ts               # Build Vite com saída direta para o Tauri
│   ├── tsconfig.json                # TypeScript estrito
│   └── src/
│       ├── components/              # Componentes com Motion Principles
│       ├── hooks/                   # useRagQuery, useInstantSearch, useMotion
│       ├── styles/                  # Tokens de Design System e animações
│       └── main.tsx                 # Entrada React
├── engine/                          # Motor Python RAG (Sidecar empacotado)
│   ├── core/                        # Banco, Vetores, Embedder
│   ├── parsers/                     # PDF, DOCX, XLSX, RTF
│   ├── rag/                         # Chunker, Versioning, Retriever, LLM
│   └── sidecar_entry.py             # Entrada otimizada para o Tauri Sidecar
```

### 3.2 Vantagens da Migração de Site para Tauri v2:
- **Tamanho e Pegada de Memória Reduzidos**: Ao contrário do Electron (que consome ~250MB em repouso), Tauri v2 usa a WebView2 já embutida no Windows 10/11, mantendo o consumo de base do frontend abaixo de 40MB de RAM.
- **Janela com Efeito Fluent/Mica Nativo**: Interface integrada com as diretrizes visuais do Windows 11.
- **Air-Gapped por Design**: Não expõe portas desnecessárias ao navegador do usuário; comunica-se via IPC interno do sistema operacional.
- **Instalador Profissional**: Geração automática de instalador `.msi` e `.exe` (NSIS) para implantação corporativa silenciosa com políticas de grupo (GPO).

---

## 4. Motion Design System (kylezantos/design-motion-principles)

### 4.1 Calibração de Lentes de Movimento

Para um sistema de conformidade e produtividade bancária de alta frequência, a ponderação das lentes é:
- **Emil Kowalski (65% - Peso Primário)**:
  - *Restrição e Velocidade Máxima*: Animações de UI de consulta devem ter duração entre **140ms e 220ms**.
  - Ações repetitivas (troca de aba, focar input, busca instantânea, copiar parecer) nunca devem fazer o usuário esperar.
  - Zero animações lentas ou ornamentais que diminuem a produtividade.
- **Jakub Krehel (25% - Peso Secundário)**:
  - *Polimento e Refinamento de Produção*: Curvas de aceleração suaves (`cubic-bezier(0.16, 1, 0.3, 1)` - Ease Out Expo), preservando continuidade espacial.
  - Prevenção total de **Layout Shift** (troca de estados sem pulos secos).
  - Transições suaves de elevação, foco e desfoque sutil nos painéis.
- **Jhey Tompkins (10% - Toque de Micro-Interação)**:
  - Micro-interações pontuais para confirmação de eventos críticos: feedback tátil visual de cópia no botão de decisão, animação de encaixe quando uma versão é sobreposta com sucesso.

### 4.2 Checklist Anti-AI-Slop (Proibições Estritas)
- ❌ **Sem pulsação indiscriminada**: Proibido `pulse` infinito em ícones e botões estáticos.
- ❌ **Sem `scale(1.05)` em todos os cards**: Evitar que passar o mouse sobre cada elemento cause zoom artificial.
- ❌ **Sem Stagger-Spam**: Proibido cascata de delay de 80ms em cada item que demora 2 segundos para carregar uma tabela de normativos.
- ❌ **Sem molas saltitantes de desenho animado**: Molas (*springs*) são restritas a amortecimento crítico (`damping: 28-32`, `stiffness: 300`, sem oscilação elástica exagerada).
- ❌ **Sem fade-ins uniformes sem direção**: Animações de entrada sempre seguem a direção física do fluxo de trabalho.

### 4.3 Especificações de Animação dos Componentes

| Elemento | Tipo de Movimento | Duração / Curva | Propósito / Experiência |
| :--- | :--- | :--- | :--- |
| **Skeleton Loader** | Shimmer linear suave em gradiente sutil | `1.4s infinite linear`, gradiente de `rgba(255,255,255,0.03)` a `0.08` | Indica carregamento sem alteração de altura de layout ao carregar parecer. |
| **Split-Screen Inspector** | Entrada lateral direcional com fade | `180ms cubic-bezier(0.16, 1, 0.3, 1)` | Abre auditor de fontes de forma integrada ao receber chunks da consulta. |
| **Progresso de Ingestão** | Barra de progresso com aceleração elástica | `220ms ease-out` com transição de largura | Mostra etapas (Parsing -> Chunking -> Embeddings -> Superseding) com ritmo orgânico. |
| **Instant Search Dropdown** | Scale Y (0.97 -> 1.0) + Fade In | `140ms ease-out` | Resposta instantânea à digitação, sem latência visual percebida. |
| **Botão Copiar Parecer** | Morfismo de ícone (Clipboard -> Checkmark) | `160ms cubic-bezier(0.34, 1.56, 0.64, 1)` | Confirmação imediata e gratificante de que a decisão está na área de transferência. |
| **Lazy Loading** | `content-visibility: auto` + fade-in suave | `150ms ease-in` no viewport | Renderização instantânea de tabelas com mais de 500 normativos sem travamento de frame. |

---

## 5. Observabilidade Enterprise

Para garantir a operação contínua em ambientes corporativos e auditorias rigorosas:

1. **OpenTelemetry (OTel)**:
   - Instrumentação de traces distribuídos de ponta a ponta:
     - `tauri.ipc.request` -> `rag.hybrid_retrieve` -> `vector.similarity_search` -> `bm25.query` -> `llm.generate`.
   - Coleta de métricas: latência P50/P95/P99 de resposta, contagem de tokens processados, taxa de acerto no cache de embeddings.
   - Suporte a exportador local OTLP (gRPC / HTTP) para coletores internos da empresa.
2. **Sentry (Error Tracking & Crashpad)**:
   - Sentry Rust SDK no processo Tauri principal (captura de panes e falhas de sistema nativo via Crashpad).
   - Sentry Browser SDK no frontend React.
   - **PII Scrubber Obrigatório**: Sanitizador estrito que remove dados de clientes, CPFs, números de contas e trechos confidenciais de normativos antes do registro de qualquer stack trace.
3. **Datadog & NewRelic**:
   - Integração com DogStatsD / OpenTelemetry Collector para dashboards corporativos de saúde de nós desktop e tempo de resposta de inferência offline.

---

## 6. Governança, Lint de Código & Arquitetura

1. **Arch-Contract & Dependency-Cruiser**:
   - Definição formal das fronteiras de camadas:
     - `UI` só pode interagir com o `Core` através dos contratos IPC tipados.
     - `Parsers` são isolados e não dependem do `Retriever`.
     - Proibição absoluta de dependências circulares.
2. **Biome**:
   - Substituição unificada de ESLint e Prettier com performance ultra-rápida em Rust (< 20ms para verificar todo o repositório).
   - Regras estritas de acessibilidade (a11y), hooks do React e formatação consistente.
3. **Commitlint & Husky**:
   - Padronização de mensagens de commit no padrão Conventional Commits:
     - `feat(tauri): ...`, `fix(motion): ...`, `perf(retriever): ...`, `test(e2e): ...`.
4. **Knip**:
   - Varredura automatizada contra código morto: detecção de arquivos não utilizados, dependências órfãs em `package.json` e exports desnecessários.
5. **Stryker Mutator**:
   - Teste de mutação para validar a robustez dos testes unitários nas regras críticas de negócio (especialmente a lógica de sobreposição de versões de normativos e filtragem anti-alucinação).

---

## 7. Estratégia de Testes Automatizados

1. **Testes Unitários & Integração (Vitest + Pytest)**:
   - **Pytest**:
     - Testes dos parsers (`test_pdf_parser.py`, `test_xlsx_parser.py`, `test_rtf_parser.py`).
     - Teste de invariantes da busca híbrida (BM25 + embeddings).
     - Teste da máquina de estados de sobreposição (`v1 -> SUPERSEDED` quando `v2` é ingerida).
   - **Vitest**:
     - Renderização e acessibilidade de todos os componentes de UI.
     - Hooks de animação e timers de transição.
2. **Testes End-to-End (Playwright)**:
   - Execução automatizada simulando o comportamento real do usuário na WebView nativa:
     - Fluxo 1: Upload de novo normativo -> conferência da desativação do anterior na tabela.
     - Fluxo 2: Pergunta no chat -> verificação da presença de citações válidas no painel de auditoria.
     - Fluxo 3: Clique no botão de cópia -> validação do conteúdo injetado no clipboard.
3. **Codecov**:
   - Integração de relatórios de cobertura com meta mínima de **90%** nos pacotes centrais de decisão (`core/`, `rag/`, `src-tauri/`).

---

## 8. User Review Required

> [!IMPORTANT]
> **Decisões Estratégicas Solicitadas**:
> 1. **Confirmação do Nome**: Aprovação da opção recomendada **`Cognitus`** ou preferência por **`Certifio`** ou **`Normasync`**.
> 2. **Estratégia de Empacotamento do Python**:
>    - **Opção A (Recomendada)**: Python embutido autônomo (Embedded Python runtime via PyInstaller / Tauri Sidecar), permitindo que o usuário final execute o `.exe` sem precisar ter Python instalado na máquina.
>    - **Opção B**: Chamada direta ao interpretador Python já existente no Windows corporativo da máquina.
> 3. **Framework do Frontend Tauri**:
>    - **Opção A (Recomendada)**: **React 19 + TypeScript + Vite + Tailwind/Vanilla Tokens**, garantindo suporte perfeito para a Skill Motion Principles (Framer Motion / Motion One / CSS Springs).
>    - **Opção B**: Manter Vanilla JS/CSS refatorado com módulos tipados para a WebView do Tauri.

---

## 9. Plano de Execução em Fases

### Fase 1: Identidade Visual & Branding
- Geração dos artefatos oficiais de ícones para Windows (`.ico`, `.png`) baseados na anatomia do logo enviado e no nome escolhido (`Cognitus`).
- Criação do componente vetorial SVG responsivo e animado do logo.

### Fase 2: Configuração do Projeto Tauri v2
- Inicialização do projeto Tauri v2 com Rust 1.80+ e WebView2.
- Configuração de capacidades de segurança (`capabilities/default.json`) para operação 100% air-gapped.
- Criação dos comandos IPC Rust conectando o frontend ao backend.

### Fase 3: Frontend com Motion Design System (Kowalski & Krehel)
- Migração dos componentes para o novo design system com temas Dark/Light e suporte a Mica/Acrylic do Windows 11.
- Implementação dos Skeletons de carregamento nos cards de parecer e inspetor de auditoria.
- Implementação das animações de entrada/saída direcional e feedback de progresso elástico.

### Fase 4: Observabilidade & Ferramentas de Qualidade
- Configuração de OpenTelemetry, Sentry com PII sanitizers, Biome, Commitlint, Knip e Stryker.

### Fase 5: Testes Unitários, Integração e E2E Playwright
- Escrita dos testes do motor de RAG e dos fluxos E2E com Playwright.
- Configuração de scripts de validação de cobertura via Codecov.

---

## 10. Plano de Verificação

### Testes Automatizados
- `npx biome check .` (verificação instantânea de qualidade e tipagem)
- `pytest tests/` (testes de parsing, chunking, recuperação híbrida e sobreposição)
- `npx vitest run` (testes unitários dos componentes e hooks de UI)
- `npx playwright test` (testes E2E de ponta a ponta dos fluxos do app)

### Verificação Manual
- Inicialização do executável nativo do Tauri no Windows (`cargo tauri dev`).
- Teste de fluidez das animações a 60/120 FPS no Windows 11.
- Ingestão de arquivos de amostra (MO 43000, Normativo Rendas) e auditoria de fontes em tempo real.
