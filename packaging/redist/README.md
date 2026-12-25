# WebView2 Runtime (opcional)

Esta pasta nao distribui binarios de terceiros por padrao.

Windows 10 e Windows 11 normalmente ja possuem o Microsoft Edge WebView2
Runtime. Para oferecer instalacao offline em maquinas sem o runtime, obtenha o
**Evergreen Standalone Installer x64** na pagina oficial da Microsoft:

https://developer.microsoft.com/microsoft-edge/webview2/#download-section

Salve-o exatamente como:

`packaging/redist/MicrosoftEdgeWebView2RuntimeInstallerX64.exe`

Quando o arquivo existe, o Inno Setup o inclui e so o executa silenciosamente
se nao detectar um WebView2 Runtime instalado. O executavel e ignorado pelo Git
e deve ter origem e integridade verificadas antes de cada release.

Na release, a Action `release-windows.yml` baixa esse mesmo arquivo do link
oficial (https://go.microsoft.com/fwlink/?linkid=2124701), confere a
assinatura da Microsoft e falha se o instalador sair sem o runtime.
