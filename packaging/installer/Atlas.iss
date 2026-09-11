#ifndef AppVersion
  #error AppVersion must be supplied with /DAppVersion=x.y.z (build_exe.bat does this)
#endif

#define AppName "Atlas"
#define AppExeName "Atlas.exe"
#define WebView2Installer "..\redist\MicrosoftEdgeWebView2RuntimeInstallerX64.exe"

[Setup]
AppId={{BE4617EF-042B-49D2-98D7-BE38B618E513}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Atlas
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}
VersionInfoDescription=Instalador do Atlas
DefaultDirName={localappdata}\Programs\Atlas
DefaultGroupName=Atlas
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\..\dist
OutputBaseFilename=Atlas-Setup-{#AppVersion}-x64
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
AppMutex=Local\AtlasDesktopApp
UninstallDisplayIcon={app}\{#AppExeName}
UninstallDisplayName={#AppName}
#if FileExists("..\atlas.ico")
SetupIconFile=..\atlas.ico
#elif FileExists("..\..\build\atlas.ico")
SetupIconFile=..\..\build\atlas.ico
#endif

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na area de trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: checkedonce

[Files]
Source: "..\..\dist\Atlas\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#if FileExists(WebView2Installer)
Source: "{#WebView2Installer}"; DestDir: "{tmp}"; Flags: deleteafterinstall
#endif

[Icons]
Name: "{group}\Atlas"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\Atlas"; Filename: "{app}\{#AppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
#if FileExists(WebView2Installer)
Filename: "{tmp}\MicrosoftEdgeWebView2RuntimeInstallerX64.exe"; Parameters: "/silent /install"; StatusMsg: "Instalando Microsoft Edge WebView2 Runtime..."; Flags: waituntilterminated; Check: WebView2RuntimeNeeded
#endif
Filename: "{app}\{#AppExeName}"; Description: "Executar Atlas"; Flags: nowait postinstall skipifsilent

[Code]
function WebView2InRoot(RootKey: Integer; RegView: TRegView): Boolean;
var
  Clients: TArrayOfString;
  ClientName, Version: String;
  I: Integer;
begin
  Result := False;
  SetRegView(RegView);
  if not RegGetSubkeyNames(RootKey, 'Software\Microsoft\EdgeUpdate\Clients', Clients) then
    exit;

  for I := 0 to GetArrayLength(Clients) - 1 do
  begin
    if RegQueryStringValue(RootKey,
         'Software\Microsoft\EdgeUpdate\Clients\' + Clients[I],
         'name', ClientName) and
       (Pos('WebView2 Runtime', ClientName) > 0) and
       RegQueryStringValue(RootKey,
         'Software\Microsoft\EdgeUpdate\Clients\' + Clients[I],
         'pv', Version) and (Version <> '') then
    begin
      Result := True;
      exit;
    end;
  end;
end;

function WebView2RuntimeInstalled: Boolean;
begin
  Result := WebView2InRoot(HKCU, rv32Bit) or
            WebView2InRoot(HKCU, rv64Bit) or
            WebView2InRoot(HKLM, rv32Bit) or
            WebView2InRoot(HKLM, rv64Bit);
end;

function WebView2RuntimeNeeded: Boolean;
begin
  Result := not WebView2RuntimeInstalled;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  { User data lives outside {app}; upgrades and uninstall leave it untouched. }
  if CurStep = ssInstall then
    ForceDirectories(ExpandConstant('{localappdata}\Atlas'));
end;
