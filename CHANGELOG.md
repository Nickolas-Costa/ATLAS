# Changelog — Atlas

Todos os lançamentos seguem [Semantic Versioning](https://semver.org):
`MAJOR.MINOR.PATCH` (ex: `V1.3.4` → tag `v1.3.4`).

- `MAJOR`: quebra de compatibilidade (mudança de API, formato do banco, protocolo).
- `MINOR`: nova funcionalidade compatível (nova ferramenta, novo formato de documento).
- `PATCH`: correção compatível (bugfix, ajuste visual, texto).

Releases são marcados com tags anotadas `vX.Y.Z` na branch `master`.
Trabalho em andamento vive em branches `redesign/...`, `feat/...` ou `fix/...`.

## [0.9.5] — Instalar agora, valores oficiais da CAIXA e Mapa mais leve

### Added
- **Instalar agora** em Configurações → Atualizações: fecha o Atlas,
  instala a versão nova e abre de novo.
- **Vincular checklist direto no programa** (Mapa → Checklists): escolha
  o documento da biblioteca e vincule, troque ou desvincule ali mesmo.
- **Expandir a pré-visualização dos Materiais** pelo botão no canto
  (Esc fecha).

### Changed
- **Regras com os valores da publicação oficial da CAIXA**: tetos da
  matriz inteira e taxas de todas as subfaixas. Ao abrir o Mapa, aparece
  "Novas regras padrão disponíveis" com a lista do que muda.
- **Regras e municípios recolhidos**: cada bloco só é montado quando você
  o abre, e a tela não trava mais com a lista longa.
- **Tabela de faixas e taxas** alinhada, com cabeçalho em dois níveis; o
  desconto de cotista virou a opção "Desconto vale para", acima da tabela.
- **Movimento**: seções abrem e fecham com animação, campos mostram o
  foco, e avisos e janelas entram e saem com suavidade. Com "reduzir
  movimento" ligado no Windows, só esmaecem.

### Fixed
- **Atualização automática falhava** (códigos 1 e 5): o instalador agora
  roda fora da pasta do Atlas e espera todas as janelas do Atlas
  fecharem.
- **WebView2 no instalador do GitHub**: o instalador publicado era gerado
  sem o WebView2 offline; agora ele vem incluído (o arquivo passa de
  cerca de 35 MB para cerca de 330 MB).

## [0.9.0] — Ferramentas no chat, checklist beta e cores

### Added
- **Botão "+" na barra de consulta**: anexar documento, normalizar
  matrícula e sugerir profissão usando o texto da caixa, e atalho para o
  checklist. O resultado entra na conversa (com "Copiar" na matrícula).
- **Checklist de documentos (beta)** na aba Checklists do Mapa: marque o
  que o cliente já entregou, veja o progresso por programa, informe o
  nome do cliente e copie as pendências. Fica salvo só neste computador.
- **Segunda cor e textura do fundo** em Configurações → Aparência: Céu,
  Verde-petróleo ou Coral; curvas de nível, brilho, pontos ou liso.
- **WebView2 incluído no instalador**: em PCs sem o componente, ele é
  instalado junto, sem internet.

### Changed
- **Indexação mais rápida**: os vetores de busca saem 4,6x mais rápido
  (PDF de 200 páginas: 5,3 s → 2,4 s), com os mesmos resultados.
- Avisos, erros e citações sem faixa colorida na lateral.

### Fixed
- **Atualização indisponível**: a tela agora explica quando a cópia aberta
  não é a instalada (por exemplo, um atalho apontando para a pasta do
  build) e pede para abrir o Atlas pelo menu Iniciar.

## [0.8.5] — Ajuste visual da Home

Reúne tudo de 0.8.0 (e 0.7.1) com o ajuste abaixo; use este instalador.

### Changed
- **Home**: destaque do Mapa sem a faixa colorida na lateral, só com a
  borda uniforme.

## [0.8.0] — Mapa em etapas, checklists e Biblioteca renovada

Inclui também as mudanças de 0.7.1, que não teve release próprio.

### Added
- **Mapa: Consulta em etapas** (Perfil → Imóvel → Resultado) com prévia
  ao lado; nas Configurações dá para trocar para página única e ocultar
  a prévia.
- **Regras de enquadramento R1–R4**: imóvel na mesma cidade, limítrofe ou
  região metropolitana deixa só o SBPE; subsídio já recebido (só no MCMV)
  tira o subsídio mas mantém o programa; imóvel novo × usado com quadros
  de critérios e aviso de possível redução de subsídio; vínculo com o
  município em destaque. Seed v3 com bloco `eligibility`.
- **Mapa: abas Tabelas e Checklists**. A aba Checklists mostra os
  documentos de cada programa a partir do checklist vinculado na
  Biblioteca e abre os programas que se aplicam à última consulta
  (botão "Documentos necessários" no resultado).
- **Biblioteca: checklists do Mapa**: vincule um documento a cada
  programa (MCMV, Pró-Cotista, SBPE, Real Fácil/EGI); os itens são lidos
  do documento sempre que ele é atualizado. O texto dos normativos fica
  só nos dados locais, nunca no app.
- **Biblioteca: envio em fila** de vários arquivos, cada um com seus
  dados, e tela final com "Visualizar", "Adicionar outros" e "Voltar".
- **Leitor de documentos** com índice, busca, modo Original (PDF) e
  Texto, e "Abrir no aplicativo".
- **Seletor de data próprio** (dd/mm/aaaa com calendário) em todos os
  campos de data.
- **Valores em R$** com milhar e vírgula automáticos.
- **Nova Home** com atalhos para Nova consulta e Tabelas.
- **Guia gerado**: grafismo geométrico próprio, em uso moderado.

### Changed
- Prompt mestre da IA mais curto: resposta direta, detalhe só quando a
  pergunta pede.
- Configurações reorganizadas: switches à direita, seletor de tema
  compacto, "Usar IA local nas consultas".
- Converter documento abre uma janela própria em vez do `prompt()`.
- Rodapé azul do guia bem mais fino.

### Fixed
- IA repetindo "DECISAO_FINAL" sem parar.
- Minimizar o quadro de decisão escondia o quadro inteiro.
- Rótulo de duas linhas desalinhava o campo vizinho.
- `/api/document-file` não enviava o conteúdo do arquivo.

## [0.7.1] — Ingestão sem travamentos e revisão visual (sem release próprio; publicado em 0.8.0)

### Changed
- **Paleta 60/30/10**: superfícies em Tinta Atlas (navy) como base,
  Atlas Blue para interação e Âmbar (`--accent`) só para a ação
  primária de cada tela, números de citação e contadores. Tema claro
  recalibrado na mesma lógica. Regras em `docs/DESIGN.md` §3.3.
- **Chat no estilo ChatGPT**: resposta do Atlas sem caixa, pergunta do
  usuário em balão, compositor único (campo que cresce com o texto,
  modo de busca, IA local e Enviar na mesma linha).
- **Home**: grade de cartões trocada por lista de atalhos com um item
  em destaque; sobrelinhas ("eyebrows") e faixas laterais coloridas
  removidas em Home, Matrícula, toasts e citações.
- **Painéis e tabelas**: sem sombra/efeito de flutuar no hover; tabela
  de Documentos sem rolagem horizontal e com destaque de linha.

### Fixed
- **Travamento em 35% ao anexar documentos**: o divisor de trechos entrava
  em laço infinito quando uma linha de tabela longa (células `a | b | c`,
  sem ponto final) vinha logo após uma quebra de linha. O início do trecho
  andava para trás e o app gerava trechos sem parar até esgotar a memória
  e fechar. Agora a quebra só acontece na segunda metade da janela e o
  avanço é garantido; um `.doc` de 50 páginas com tabelas indexa em ~1 s.
- **Proteção contra travamentos**: ingestão com tempo limite total (300 s)
  e encerramento por ociosidade (60 s sem sinal de vida), com mensagem
  clara em vez de ficar parado. Conversão de arquivos limitada a 120 s.
  Limite de 20.000 trechos por documento.
- **Uma ingestão por vez**: um segundo envio enquanto outro processa é
  recusado com aviso (antes, dois envios simultâneos disputavam o índice
  vetorial).
- A barra de progresso não acumula mais consultas quando o servidor está
  ocupado; jobs antigos são descartados da memória.
- Hierarquia de títulos no inspetor de citações (estado vazio).

## [0.7.0] — Leitor de documentos, pacotes ZIP e Biblioteca

Inclui o Mapa (0.6.0, não publicado separadamente).

### Fixed
- **Word 97-2003 (.doc/.dot)**: texto lido pela piece table do arquivo
  (antes saía corrompido, em caracteres asiáticos). Tabelas viram
  `campo | valor`, hyperlinks mostram só o texto visível. `.doc` que na
  verdade é RTF ou HTML (comum em intranets) também é lido. Arquivo
  protegido por senha ou Word 6/95 gera erro claro em vez de lixo indexado.
- **RTF**: leitor reescrito como máquina de estados; RTF salvo pelo Word
  (tabelas de fontes, estilos, listas, temas) não vaza mais para o texto.
- **Upload**: o rótulo de versão padrão (`v1 · Vigente`) era recusado pelo
  servidor, e todo upload sem versão preenchida falhava ("Versão inválido").
- **Biblioteca**: após um upload, Categoria/Código ficavam preenchidos e o
  próximo arquivo substituía o anterior sem aviso. Agora os campos são
  limpos e substituir uma versão vigente pede confirmação.
- **Vigência**: não há mais data inventada (`2026-03-01` ou mês atual);
  sem data no arquivo ou no formulário, aparece "não informada".
- **Visor**: cabeçalho não se espreme mais; botão PDF só aparece para PDF
  (clicar num trecho de .doc/.zip não abre mais o binário).
- **PDF**: sem texto selecionável (digitalizado) gera mensagem clara; PDF
  ilegível não indexa mais bytes binários como texto.
- **CSV** do Excel em português (cp1252, `;`) mantém acentos e colunas.
- **Exportar PDF**: documento inteiro, multipágina, com acentos e xref
  válido (antes só as 30 primeiras linhas). DOCX/ODT exportados não quebram
  com caracteres de controle vindos de .doc.

### Added
- **Pacotes ZIP**: aceitam .doc/.dot/.odt e todos os formatos suportados;
  um anexo ilegível não derruba o pacote; nomes com acento de ZIPs do
  Windows (cp850) aparecem corretos; arquivos de lixo (`__MACOSX`, `~$`,
  `Thumbs.db`) ignorados; primeira seção "Conteúdo do pacote" lista o que
  foi indexado e o que ficou de fora (e por quê).
- Exportar como **Markdown (.md)**.
- Observações e palavras-chave disponíveis para qualquer arquivo anexado.
- Pacote ZIP: o manual principal (mesmo nome do pacote, "principal" ou
  "manual") vem antes dos demais textos e dos anexos/formulários/tabelas.

### Changed
- Limite de upload: 8 MB → 30 MB (pacotes ZIP), com aviso no app antes do
  envio.
- Nova dependência: `olefile` 0.47 (BSD) para Word 97-2003.
- Leitor RTF ~4x mais rápido em arquivos grandes (texto lido em blocos).

### Atualizando
- Documentos `.doc`/`.dot`/`.rtf`/`.zip` anexados em versões anteriores foram
  indexados pelo leitor antigo e podem conter trechos ilegíveis: anexe-os de
  novo na mesma categoria para substituir.

## [0.6.0] — Mapa: condições habitacionais e guia CAIXA

### Added
- Aba **Mapa** (logo após Início, card principal da Home): consulta de
  condições habitacionais por renda, região, cotista e município/classificação
  urbana (faixa, taxa normal/cotista, limite do imóvel, subsídio de referência).
- Base de regras versionada com fonte, data e status por regra (confirmada /
  do usuário / pendente) e vigência; só o texto oficial do CCFGTS de
  17/12/2026 consta como confirmado.
- Editor de regras com validação, histórico (diff, restauração sem apagar
  versões), restaurar padrão, aviso de novas regras padrão e cadastro de
  municípios.
- Gerador do Guia de Financiamento Habitacional (A4 paisagem) com prévia e
  impressão/PDF; logos e fontes lidos de `%LOCALAPPDATA%\Atlas\brand`, fora
  do repositório; marca do parceiro configurável.
- SBPE com enquadramento **SFH / SFI**: SFH até R$ 2,25 milhões (teto de 12%
  de custo efetivo, prazo de até 420 meses, parcela até 30% da renda, cota até
  80%, FGTS permitido); acima do teto, SFI sem limite e sem FGTS. Campo
  opcional "Valor do imóvel" na Consulta, edição em Regras › Modalidades e
  bloco no guia. Valores informados pelo usuário (status "do usuário");
  padrão de regras `seed_version` 2.
- Documentação do módulo em `docs/MAPA.md`.

### Changed
- Home: o Mapa passa a ser a capacidade principal (`DECISIONS §22/§23`); a
  busca documental permanece na Home e na navegação.

## [0.5.3] — Hub do Atlas e atualização in-app

### Added
- Home hub apresenta Busca, Biblioteca, Ferramentas e Matrícula, preservando a
  proposta ampla do Atlas e destacando a busca documental.
- Atalhos da Home abrem diretamente cada área; Matrícula continua acessível
  como ferramenta de apoio.
- Atualizador in-app para Windows instalado: consulta diária de releases
  estáveis, validação de SHA-256, download em background e instalação após o
  encerramento normal do app.
- Configurações agora mostram estado, versão, última verificação e preferência
  para atualizações automáticas.

### Fixed
- Contagem de caracteres removidos agora conta ocorrências, não apenas tipos
  únicos; pontuação aparada no início/fim também é contabilizada.
- A normalização agora informa separadamente caracteres transliterados e
  removidos. Alterar a entrada limpa o resultado antigo para evitar cópia
  acidental de uma saída obsoleta.
- A inicialização prepara a área de consulta sem substituir a Home selecionada.

## [0.5.1] — Suporte a múltiplos formatos de documentos, IA local gerativa embarcada, modal de aviso e refinamento de layout

### Added
- **Conversor de Documentos & Suporte Multi-Formato**: Suporte amplo para arquivos `.docx`, `.docm`, `.dotx`, `.dotm`, `.doc`, `.dot`, `.rtf`, `.odt`, `.pdf`, `.txt`, `.md`, `.xlsx`, `.csv`, `.zip`. Módulo `DocumentConverter` para conversão e exportação entre PDF, Word, Texto, RTF, ODT e HTML.
- **Progresso Real de Ingestão & Botão de Cancelamento**: Indicador percentual honesto de ingestão com rota `POST /api/cancel-upload` e botão de cancelamento imediato.
- **Modal de Aviso para IA Local Ausente/Indisponível**: Modal `#llm-modal` acionado quando o usuário tenta ativar a IA local sem modelo `.gguf` válido ou sem biblioteca ativa, oferecendo opções de **Baixar modelo (.gguf)** e **Abrir pasta de modelos**.
- **Empacotamento Completo do `llama-cpp-python`**: Inclusão de DLLs binárias nativas de C++ do `llama_cpp` na compilação do PyInstaller (`packaging/Atlas.spec` e `packaging/Atlas-OneFile.spec`).
- **Expurgo de Documentos de Demonstração**: Botão `Remover amostras` (`#btn-purge-samples`) e rota `POST /api/purge-samples` para exclusão completa de amostras fictícias.

### Fixed
- **Deslocamento e Esmagamento de Inputs no Verificador de Ocupação**: Ajuste do CSS `.input-row` para evitar que o select "Todas" esmague o campo de texto.
- **Pareamento e Grid de Painéis**: Reorganização dos painéis em Ferramentas para pareamento simétrico de cartões por altura, eliminando espaços fantasmas verticais.

### Changed
- **Barra de Ações Compacta em "Ajeitar texto"**: Substituição dos botões grandes por uma barra de ferramentas integrada (`.mat-toolbar`) com botões compactos (`Ajeitar`, `Organizar com IA`) e ícones de atalho (`Copiar`, `Limpar`).

## [0.5.0] — MVP Release: Visualizador de PDF, layout responsivo e gestão de histórico

### Added
- **Visualizador de PDF integrado e vinculado aos trechos (Chunks)**: Novo endpoint `/api/document-file` para servir os arquivos fonte com validação estrita de segurança e traversal. Renderização via iframe com salto direto de página (`#page=N`) e alternância entre PDF e trechos de texto.
- **Botões de gestão do histórico na barra lateral**: Botão de limpeza de conversas vazias e botão de exclusão de todas as conversas dispostos lado a lado.
- **Exclusão completa de sessões de chat**: Endpoint `POST /api/delete-all-sessions`.

### Changed
- **Grid CSS responsivo e dinâmico** em Ferramentas e Configurações (`repeat(auto-fit, minmax(320px, 1fr))`), resolvendo bugs de espaçamento e lacunas desproporcionais.
- **Limpeza visual de marca**: Remoção do subtítulo "Orientação em meio à informação" e remoção de textos redundantes das Configurações.
- **Automação do build standalone**: Executável e instalador independentes gerados via PyInstaller e atualização automática do atalho `.lnk` no Desktop do usuário.

## [0.4.1] — Ajeitar texto + glossário recolhível + docs de agentes

### Changed
- Normalizador virou **Ajeitar texto**: translitera acentos (`ç→c`, `á→a`,
  `º→O`), preserva caixa original e pontuação padrão, só remove o que quebra.
  Botões **Ajeitar** / Organizar com IA / Copiar / **Limpar campos**.
- Glossário com lista recolhida (contagem) e formulário atrás de botão.

### Added
- `docs/adr/` com ADR-001 (OCR de imagens, proposta) e `agents/AGENTS.md`
  operacional para agentes (regras, mapa, contratos, comandos, fluxo).

## [0.4.0] — Ferramentas: profissões oficiais + matrícula

### Added
- **Seed oficial de profissões** (153 formais + 149 informais, com códigos do
  sistema) em `seed_data/professions.json`, embutido no instalador. Na primeira
  execução popula a tabela; listas já editadas nunca são sobrescritas.
- **Sinônimos por grupo** (ex: "cabeleireira" casa o grupo cabeleireiro via
  radical + sinônimos extraídos) incluídos no ranking e editáveis in-app.
  Códigos numéricos seguem internos (fora da UI).
- **Importador** `packaging/tools/import_professions.py`: converte TXTs brutos
  (`<option value="cod">NOME</option>`) para o JSON versionado — base para
  futuras atualizações da lista oficial.
- **Normalizador de matrícula** (Ferramentas): botão **Limpar** determinístico
  (maiúsculas, sem especiais, relata o que saiu) + botão **Organizar com IA**
  (só com modelo instalado; verificação garante que nada se perdeu) + copiar.
  Endpoints `POST /api/tools/normalize-matricula` e `/organize-matricula`.
- **Seletor de profissões** (endpoints): `GET /api/professions`,
  `POST /api/professions/{add,update,delete,match}` — top-3 com
  `score`, `matched` e categoria.

## [0.3.0] — UX overhaul (branch `release/v0.2.0`)

### Added (rodada 2)
- Visualizador de documento dentro do chat (volta p/ chat; citação rola até o trecho).
- Tabela Documentos com Ver/Substituir/Excluir; `POST /api/delete-document`.
- Upload de PDF com Observações + Palavras-chave (seção citável); erro real exibido.
- Sidebar colapsável (trilho de ícones, persistente); Nova consulta e resultados
  levam para a Buscar; link Hugging Face nas Configurações.
- Caminho da pasta de modelos clicável (abre o Explorer); `/api/meta` expõe `models_dir`.
- Verificador de ocupação: filtro Todas/Formal/Informal, lista recolhida por
  grupo com contagem, formulário oculto, origem official/user e botão
  Restaurar lista padrão (migração de schema incluída).
- Normalizador de matrícula: limpeza determinística + organizar com IA (verificado).
- Planos em `docs/ROADMAP_FERRAMENTAS.md` (normalizador, composer, conformidade).
- Aba Auditoria (somente leitura); upload com progresso honesto (indeterminado +
  cronômetro); 2ª instância foca a janela; CI com unittest no push; ICO/SVGs oficiais.
- Citações numeradas com barra de relevância; manutenção nas Configurações.

### Added
- Glossário editável (adicionar, renomear/alterar, excluir) com `GlossaryManager`
  herdando `BaseManager` (`core/crud.py`) e `GlossaryList` herdando `EntityList` no JS.
- Upload de arquivo real (base64, extensões e tamanho validados) + arrastar-e-soltar
  global com overlay; anexo movido para a aba Documentos.
- Inspetor como gaveta (persistente), quadro de decisão sob demanda e minimizável.
- Tema e Anônimo no topbar; toasts e modal de confirmação no lugar de `alert`/`confirm`.
- Configurações com painel IA local editável (modelo detectado + usar-por-padrão).
- Manutenção local: `POST /api/prune-sessions` + botão Excluir conversas vazias.
- Sessão nasce na primeira pergunta; consulta vazia nunca salva nem audita.
- Testes: jornada completa (consulta, upload, glossário, profissões, matrícula,
  viewer, segurança) + contrato UI + sintaxe JS (32 testes verdes, isolados).

### Removed
- Botões mortos Coleções/Favoritos; linha “Telemetria” das Configurações.

## [0.2.0] — 2026-09-07 — Hardening, packaging e identidade (branch `release/v0.2.0`)

### Security
- API local com token por execução (`X-Atlas-Token`), validação de `Host` e CSP.
- Servidor estático sem path traversal; uploads com metadados validados e
  arquivos temporários isolados em `%LOCALAPPDATA%\Atlas\temp`.
- Sanitização HTML na UI, sem `onclick` inline; busca com escape.
- ZIP com proteção contra traversal, links, excesso de arquivos e expansão abusiva.
- Modo anônimo agora realmente não persiste histórico nem auditoria.

### Fixed
- RAG aplica `SIMILARITY_THRESHOLD`, confiança em `[0,1]` e sem conclusões fixas.
- Ingestão valida parsing/chunks antes de substituir; troca transacional no
  SQLite com rollback do índice JSON; índice com escrita atômica e metadados.
- Entrada desktop única (`app.py`), instância única, porta dinâmica, readiness
  real e shutdown limpo; `run.py` mantido como compatibilidade.
- Dados do usuário em `%LOCALAPPDATA%\Atlas` com migração única do legado;
  recursos (`ui/`, `sample_data/`, `VERSION`) via `sys._MEIPASS`.
- Dependências fixadas (`requirements.txt` / `requirements-build.txt`) com `pypdf`.

### Packaging
- Build `PyInstaller onedir windowed` (`packaging/Atlas.spec`) e instalador
  por usuário Inno Setup (`Atlas-Setup-<versão>-x64.exe`).
- Ícone oficial: SVGs da UI seguem `docs/atlas-logo-reference.png`;
  `packaging/atlas.ico` versionado e embutido no executável, atalhos e instalador.
- `build_exe.bat` exige `packaging/atlas.ico` e cria `Atlas.lnk` no Desktop;
  instalador com atalho no Desktop marcado por padrão.
- `build_exe.bat` (`--app-only` opcional); WebView2 offline incluído apenas se
  `packaging/redist/MicrosoftEdgeWebView2RuntimeInstallerX64.exe` existir.
- Workflow `release-windows.yml` com assinatura opcional via secrets.

### UI
- Tema com controle segmentado sincronizado (sidebar + Configurações),
  ícones sol/lua e `aria-checked`; sem `●`/`○` improvisados.
- Entrada de consulta em linha única compacta: filtro de biblioteca + switch
  "IA local" fixo à direita (sem texto de status; tooltip explica).
  Pílula de modo do topbar removida por redundância com o switch.
- Botão Inspetor compacto e fixo sobre as sugestões; sidebar com logo
  alinhada no trilho recolhido; pílulas de versão mantidas.

## [0.1.0] — 2026-09-07 — Rebrand Atlas (branch `redesign/atlas-v1.0.0`)

### Added
- Identidade Atlas: tokens do `docs/DESIGN.md v1.0` (Atlas Blue `#4C8DFF`,
  superfícies, raios, Inter, ícones Lucide outline, motion funcional).
- Assets provisórios da marca em `ui/assets/` (símbolo, mono, ícone de app,
  favicon). Geometria final ainda pendente — ver `docs/DESIGN.md §32`.
- Entrada desktop `app.py` + `Atlas.bat` (janela própria via pywebview
  quando instalado; fallback para navegador local).
- `VERSION`, `CHANGELOG.md`, `docs/PRODUCT.md`, `docs/ARCHITECTURE.md`.
- Migração automática do banco legado `caixa_rag.sqlite` → `atlas.sqlite`.

### Changed
- Rebrand geral `CAIXA RAG` → **Atlas** (código, UI, docs, scripts).
  `CaixaRAGAssistant` → `AtlasAssistant` (alias legado mantido).
  `CAIXA_GLOSSARY` → `ATLAS_GLOSSARY` (alias legado mantido).
- `DOCS/` → `docs/` (minúsculo, conforme `DECISIONS §28`).
- UX search-first: Atlas Search no topo, Citation Inspector lateral,
  navegação Início/Buscar/Documentos/Ferramentas/Configurações.
- Removidos padrões anti-Slop: glow, neon, glassmorphism dominante,
  gradientes em botões, emojis como linguagem da UI, fontes externas
  (offline-first: sem Google Fonts).
- Pasta do projeto unificada em `Atlas/` (eliminado o nível `RAG-CAIXA/`).

### Deprecated
- `start.bat` (mantido como shim que chama `Atlas.bat`).
- Nomes `CaixaRAGAssistant`, `CAIXA_GLOSSARY`, `caixa_rag.sqlite`.

### Notes
- Plano legado `implementation_plan.md` (proposta `Cognitus`, motion
  decorativo) foi arquivado em `docs/archive/` e está **substituído** pelas
  decisões do Atlas (`docs/DECISIONS.md` + `docs/DESIGN.md`).
