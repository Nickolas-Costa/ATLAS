# Atlas

Ferramenta desktop local-first para organizar, pesquisar e relacionar
informacoes de trabalho. O servidor escuta somente em `127.0.0.1`, os dados
permanecem na maquina e nao ha telemetria.

> O sistema nao substitui os sistemas corporativos. Ele reduz o trabalho
> necessario para usa-los.

Documentacao complementar: [produto](docs/PRODUCT.md),
[design](docs/DESIGN.md), [arquitetura](docs/ARCHITECTURE.md),
[decisoes](docs/DECISIONS.md), [termos de uso](docs/TERMOS_DE_USO.md),
[privacidade](docs/PRIVACIDADE.md) e [créditos de terceiros](docs/THIRD_PARTY_NOTICES.md).

## Instalacao (usuario final)

1. Execute `Atlas-Setup-<versao>-x64.exe` (instalação por usuário, sem admin).
2. Marque **Criar atalho na área de trabalho** (vem marcado por padrão).
3. Abra pelo atalho **Atlas** — sem terminal, sem Python, sem configuração.
4. Na primeira abertura, os documentos de demonstração são indexados
   automaticamente. Seus dados ficam em `%LOCALAPPDATA%\Atlas` e sobrevivem
   a atualizações. Desinstalar **não apaga** seus dados (apague a pasta
   manualmente se desejar).

> **Aviso SmartScreen:** o instalador ainda não possui assinatura digital
> paga (Authenticode), então o Windows pode exibir “editor desconhecido”.
> É um aviso de reputação, não um erro do app.
>
> **WebView2:** Windows 10/11 normalmente já incluem o runtime. Em máquina
> offline sem ele, o instalador o aplica silenciosamente se o redistribuível
> oficial tiver sido incluído no setup.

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
atalhos e no instalador. Após o build, `build_exe.bat` cria `Atlas.lnk` no
Desktop apontando para `dist\Atlas\Atlas.exe`; o instalador também cria o
atalho no Desktop (marcado por padrão).

## WebView2

Windows 10 e Windows 11 normalmente ja incluem o Microsoft Edge WebView2
Runtime. Por isso nenhum redistribuivel e versionado ou exigido no build.

Para suportar instalacao offline em uma maquina sem o runtime, baixe o
**Evergreen Standalone Installer x64** na
[pagina oficial da Microsoft](https://developer.microsoft.com/microsoft-edge/webview2/#download-section)
e salve como
`packaging\redist\MicrosoftEdgeWebView2RuntimeInstallerX64.exe`. O instalador
do Atlas so o inclui quando o arquivo existe e so o executa silenciosamente
quando o runtime nao esta instalado.

## Instalacao

O Inno Setup instala por usuario em `%LOCALAPPDATA%\Programs\Atlas`, sem pedir
elevacao, cria atalho no menu Iniciar e oferece atalho opcional na area de
trabalho. A entrada de desinstalacao e criada pelo Windows. A desinstalacao nao
remove `%LOCALAPPDATA%\Atlas`, preservando os dados locais.

## Versao

O projeto segue SemVer em `VERSION`, `CHANGELOG.md` e tags `vX.Y.Z`.

## Privacidade (resumo)

100% offline: servidor só em `127.0.0.1`, sem telemetria, sem conta, sem nuvem.
Dados em `%LOCALAPPDATA%\Atlas`. O Modo anônimo não salva histórico nem
auditoria. Detalhes em [privacidade](docs/PRIVACIDADE.md).

## Termos de uso (resumo)

Ferramenta independente de produtividade; não substitui sistemas corporativos
nem possui vínculo institucional. O usuário responde pelos documentos inseridos.
Software fornecido “como está”, sem garantias. Detalhes em
[termos de uso](docs/TERMOS_DE_USO.md).

## Créditos de terceiros (resumo)

Python (PSF), pywebview 6.2.1 (BSD), pypdf 6.14.2 (BSD), PyInstaller 6.21.0,
Inno Setup 6 e WebView2 Runtime (Microsoft, do sistema). Lista completa com
versões em [créditos de terceiros](docs/THIRD_PARTY_NOTICES.md).

## Licenca

Licença de código aberto **não-comercial** (source-available): uso pessoal,
acadêmico e colaboração liberados; venda, SaaS pago e exploração comercial
exigem autorização escrita. Ver `LICENSE`. Contato comercial:
**Contact.nickolascosta@gmail.com**.
