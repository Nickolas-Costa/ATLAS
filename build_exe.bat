@echo off
setlocal EnableExtensions
pushd "%~dp0"

set "BUILD_INSTALLER=1"
if /I "%~1"=="--app-only" set "BUILD_INSTALLER=0"
if /I not "%~1"=="" if /I not "%~1"=="--app-only" (
  echo Uso: build_exe.bat [--app-only]
  popd
  exit /b 2
)

if not exist "VERSION" (
  echo ERRO: arquivo VERSION nao encontrado.
  popd
  exit /b 1
)
set /p "ATLAS_VERSION=" < "VERSION"
if not defined ATLAS_VERSION (
  echo ERRO: arquivo VERSION vazio.
  popd
  exit /b 1
)

if not exist "build" mkdir "build"
if not exist "packaging\atlas.ico" (
  echo ERRO: packaging\atlas.ico nao encontrado. Coloque o ICO oficial nesse caminho e rode novamente.
  popd
  exit /b 1
)

echo Construindo Atlas %ATLAS_VERSION% em modo onedir/windowed...
python -m PyInstaller --noconfirm --clean "packaging\Atlas.spec"
if errorlevel 1 (
  popd
  exit /b 1
)

echo Construindo Atlas %ATLAS_VERSION% em modo unico executavel (Standalone single-file)...
python -m PyInstaller --noconfirm --clean "packaging\Atlas-OneFile.spec"
if errorlevel 1 (
  popd
  exit /b 1
)

echo Construindo helper de atualizacao...
python -m PyInstaller --noconfirm --clean --onefile --windowed --name Atlas-Update-Helper --distpath "dist\Atlas" --workpath "build\update-helper-work" --specpath "build\update-helper-spec" "packaging\tools\atlas_update_helper.py"
if errorlevel 1 (
  popd
  exit /b 1
)

echo Criando atalho no Desktop para teste local...
python "packaging\tools\create_shortcut.py"
if errorlevel 1 (
  echo AVISO: nao foi possivel criar o atalho no Desktop.
)

if "%BUILD_INSTALLER%"=="0" (
  echo Aplicacao criada em dist\Atlas e executavel unico em dist\Atlas-Standalone.exe.
  popd
  exit /b 0
)

set "ISCC_EXE="
for %%I in (ISCC.exe) do if not "%%~$PATH:I"=="" set "ISCC_EXE=%%~$PATH:I"
if not defined ISCC_EXE if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC_EXE if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC_EXE if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC_EXE (
  echo ERRO: Inno Setup 6 nao encontrado. Use --app-only para gerar somente a aplicacao.
  popd
  exit /b 1
)

echo Criando instalador por usuario...
if not exist "packaging\redist\MicrosoftEdgeWebView2RuntimeInstallerX64.exe" (
  echo AVISO: WebView2 redist ausente em packaging\redist — o instalador sairá sem o runtime offline. Corrija antes de distribuir.
)
"%ISCC_EXE%" /Qp "/DAppVersion=%ATLAS_VERSION%" "packaging\installer\Atlas.iss"
if errorlevel 1 (
  popd
  exit /b 1
)

echo Artefato: dist\Atlas-Setup-%ATLAS_VERSION%-x64.exe
popd
exit /b 0
