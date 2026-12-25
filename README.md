# Atlas

Ferramenta desktop local-first para organizar, pesquisar e relacionar
informacoes de trabalho. O servidor escuta somente em `127.0.0.1`, os dados
permanecem na maquina e nao ha telemetria.

> O sistema nao substitui os sistemas corporativos. Ele reduz o trabalho
> necessario para usa-los.

**Proposta do produto:** orientar o trabalho com informação — organizar,
encontrar, compreender e relacionar documentos, com ferramentas locais de
apoio. A tela inicial é um hub que apresenta esses caminhos; a busca documental
permanece central. Matrícula é uma das ferramentas, não o foco definidor do
Atlas.

Documentacao complementar: [produto](docs/PRODUCT.md),
[design](docs/DESIGN.md), [arquitetura](docs/ARCHITECTURE.md),
[decisoes](docs/DECISIONS.md), [termos de uso](docs/TERMOS_DE_USO.md),
[privacidade](docs/PRIVACIDADE.md), [créditos de terceiros](docs/THIRD_PARTY_NOTICES.md) e
[manual de teste](docs/MANUAL_DE_TESTE.md).

## O que o Atlas faz

- **Mapa:** base de regras de financiamento habitacional CAIXA com fonte e
  status por regra: consulta (faixa, taxa, limite do imóvel), editor com
  histórico e gerador do Guia de Financiamento Habitacional em PDF. Informativo:
  não substitui simulação, análise de crédito nem as condições oficiais da
  CAIXA. Logos e fontes da marca ficam em `%LOCALAPPDATA%\Atlas\brand` (fora
  do repositório). Ver [docs/MAPA.md](docs/MAPA.md).
- **Atlas Search:** busca instantânea em documentos e itens, com `/` focando a busca pelo teclado.
- **Respostas com fonte:** toda resposta indica documento, versão e trecho de origem, com inspetor de citações lateral.
- **Biblioteca local:** cada categoria mantém apenas a versão vigente; a nova versão validada substitui a anterior.
- **Modo anônimo:** quando ativado, nada é salvo — nem histórico nem auditoria.
- **IA local opcional:** raciocínio com modelo GGUF na máquina (quando presente em `%LOCALAPPDATA%\Atlas\models`); sem modelo, resposta extrativa rápida com citações.
- **Ferramentas locais:** glossário editável, verificador de ocupação (302 oficiais pré-carregadas, lista recolhível e restaurável), conversor e normalizador de matrícula. A matrícula é limpeza textual revisável, não validação cadastral. Roteiro em [roadmap de ferramentas](docs/ROADMAP_FERRAMENTAS.md).
- **Uso offline atualmente:** sem conta, nuvem ou telemetria. O único acesso
  externo do app instalado é a consulta de releases do GitHub pelo atualizador
  in-app (sem envio de conteúdo ou dados pessoais).

## Como usar

1. Abra o **Atlas** pelo atalho no Desktop ou no menu Iniciar. A tela inicial
   resume os caminhos do app: **Mapa**, **Buscar**, **Documentos**, **Ferramentas** e
   **Matrícula**.
2. Para encontrar e compreender informação, escolha **Buscar**. Use
   **Atlas Search** para achar conteúdo ou pergunte no campo de consulta
   (`Consultar`).
   O quadro de decisão só aparece após a primeira resposta.
3. Confira as fontes no **Inspetor de citações** (ocultável pela seta `>`,
   reabre pelo botão **Inspetor**). Clique em **Ver trecho no documento**
   para ler o trecho no visualizador interno (botão **Chat** volta).
4. Para anexar um documento, vá em **Documentos → Anexar documento**
   (anexe o arquivo, arraste para o app ou cole o texto). Na tabela dá para
   **Ver**, **Substituir** e **Excluir** cada documento.
5. **Matrícula** continua disponível como ferramenta de apoio: cole o texto,
   clique **Normalizar** (ou use `Ctrl+Enter`), revise a saída e copie. A
   limpeza não confirma validade cadastral sem regra de formato aprovada.
   **Anônimo** aparece na área Buscar e só se aplica às consultas. A sidebar
   recolhe pela seta no topo (vira trilho de ícones).
6. A aba **Auditoria** mostra as consultas registradas (anônimas não registram).

Na primeira abertura, os documentos de demonstração são indexados
automaticamente. Seus dados ficam em `%LOCALAPPDATA%\Atlas` e sobrevivem
a atualizações. Desinstalar **não apaga** seus dados (apague a pasta
manualmente se desejar).

## Tecnologias

- **Python 3.14** — backend local (stdlib: `http.server`, `sqlite3`).
- **pywebview** — janela desktop nativa sobre o WebView2 do Windows.
- **SQLite + índice vetorial JSON** — biblioteca, histórico e auditoria locais.
- **Embeddings locais + pypdf** — busca semântica e leitura de PDFs, tudo offline.
- **PyInstaller (`onedir`, `windowed`, x64, sem UPX)** — executável autocontido.
- **Inno Setup 6** — instalador por usuário (`Atlas-Setup-<versao>-x64.exe`).
- **Microsoft Edge WebView2** — motor web da janela; o instalador inclui o
  runtime oficial e o aplica automaticamente quando a máquina não o possui.

## Instalacao

1. Execute `Atlas-Setup-<versao>-x64.exe` (instalação por usuário, sem admin).
2. Marque **Criar atalho na área de trabalho** (vem marcado por padrão).
3. Abra pelo atalho **Atlas** — sem terminal, sem Python, sem configuração.

O instalador instala em `%LOCALAPPDATA%\Programs\Atlas`, cria atalho no menu
Iniciar e registra a desinstalação no Windows. A desinstalação preserva
`%LOCALAPPDATA%\Atlas` (seus documentos e histórico).

## Desenvolvimento

Requer Python e usa `app.py` como entrypoint:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

Opcoes uteis:

```powershell
python app.py --browser
python app.py --no-browser --port 8080
```

O Atlas usa uma janela nativa via pywebview. Se ela nao estiver disponivel em
desenvolvimento, o entrypoint abre o navegador local como fallback.

## Dados e privacidade

Arquivos mutaveis nunca ficam na pasta de instalacao. Banco, documentos,
modelos, logs e perfil do WebView ficam em `%LOCALAPPDATA%\Atlas` e sobrevivem
a atualizacoes e desinstalacao. Defina `ATLAS_DATA_DIR` apenas se precisar
alterar esse local.

O pacote contem somente os recursos imutaveis `ui/**`, `sample_data/**` e
`VERSION`. A pasta de desenvolvimento `data/**` nunca e incluida.

## Build Windows

O build recomendado e PyInstaller `onedir`, `windowed`, x64 e sem UPX. Use um
Python x64 em um ambiente limpo e instale as dependencias fixadas:

```powershell
py -m venv .venv-build
.venv-build\Scripts\python -m pip install --upgrade pip
.venv-build\Scripts\python -m pip install -r requirements-build.txt
.venv-build\Scripts\activate
build_exe.bat
```

O script gera `dist\Atlas\` e, com Inno Setup 6 instalado,
`dist\Atlas-Setup-<versao>-x64.exe`. Para gerar apenas a aplicacao use
`build_exe.bat --app-only`.

A versao e lida de `VERSION` e aplicada ao executavel e ao instalador. O ICO
oficial (`packaging/atlas.ico`) e embutido automaticamente no `.exe`, nos
atalhos e no instalador. O instalador cria o atalho no Desktop (marcado por
padrão). O build não cria atalho: um atalho para `dist\Atlas\Atlas.exe` abriria
a cópia de teste, que não tem o atualizador.

## WebView2

O instalador inclui o **Microsoft Edge WebView2 Runtime (Evergreen Standalone
x64, oficial)** e o aplica silenciosamente apenas nas máquinas onde o runtime
ainda não está instalado. Windows 10/11 normalmente já o possuem, caso em que
nada é instalado.

Para o build, baixe o instalador na
[pagina oficial da Microsoft](https://developer.microsoft.com/microsoft-edge/webview2/#download-section)
e salve como
`packaging\redist\MicrosoftEdgeWebView2RuntimeInstallerX64.exe`.
O build avisa se o arquivo estiver ausente.

## Versao

O projeto segue SemVer em `VERSION`, `CHANGELOG.md` e tags `vX.Y.Z`.

## Atualizações in-app

Na instalação oficial para Windows, o Atlas verifica releases estáveis do
GitHub em segundo plano (no máximo uma vez por dia), baixa o instalador
compatível e o aplica depois que o app é fechado normalmente. O SHA-256
publicado pelo GitHub é verificado antes da instalação. Builds de
desenvolvimento e standalone não se atualizam automaticamente. Detalhes e
limitações em [docs/UPDATE_PLAN.md](docs/UPDATE_PLAN.md).

## Privacidade (resumo)

Servidor só em `127.0.0.1`, sem telemetria, conta ou envio de dados pessoais.
O atualizador consulta releases e baixa o instalador do repositório oficial no
GitHub. Dados em `%LOCALAPPDATA%\Atlas`. O Modo anônimo não salva histórico nem
auditoria. Detalhes em [privacidade](docs/PRIVACIDADE.md).

## Termos de uso (resumo)

Ferramenta independente de produtividade; não substitui sistemas corporativos
nem possui vínculo institucional. O usuário responde pelos documentos inseridos.
Software fornecido “como está”, sem garantias. Detalhes em
[termos de uso](docs/TERMOS_DE_USO.md).

## Créditos de terceiros (resumo)

Python (PSF), pywebview 6.2.1 (BSD), pypdf 6.14.2 (BSD), PyInstaller 6.21.0,
Inno Setup 6 e WebView2 Runtime (Microsoft). Lista completa com
versões em [créditos de terceiros](docs/THIRD_PARTY_NOTICES.md).

## Licenca

Licença de código aberto **não-comercial** (source-available): uso pessoal,
acadêmico e colaboração liberados; venda, SaaS pago e exploração comercial
exigem autorização escrita. Ver `LICENSE`. Contato comercial:
**Contact.nickolascosta@gmail.com**.
