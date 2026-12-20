# Créditos de Terceiros — Atlas

O Atlas é construído sobre software de código aberto e componentes Microsoft. Versões fixadas em `requirements.txt` / `requirements-build.txt`.

## Runtime (dentro do app)

| Componente | Versão | Licença | Uso |
|---|---|---|---|
| Python | 3.14.x (CPython) | PSF License | Interpretador embutido via PyInstaller |
| pywebview | 6.2.1 | BSD-3-Clause | Janela desktop nativa |
| pythonnet / clr_loader | 3.1.0 / 0.3.1 | MIT | Ponte .NET do pywebview no Windows |
| bottle / proxy_tools | 0.13.4 / 0.1.0 | MIT | Dependências do pywebview |
| pypdf | 6.14.2 | BSD-3-Clause | Extração de texto de PDFs |
| olefile | 0.47 | BSD-2-Clause | Leitura de Word 97-2003 (.doc/.dot) |
| cffi / pycparser / typing_extensions | 2.1.1 / 3.0 / 4.16.0 | MIT / BSD / PSF | Dependências transitivas |
| Microsoft Edge WebView2 Runtime | Evergreen (sistema) | Microsoft (proprietário) | Motor web da janela; **não** redistribuído — usa o do sistema ou instalador oficial offline opcional |

## Build / empacotamento (não vão para o usuário final)

| Componente | Versão | Licença |
|---|---|---|
| PyInstaller | 6.21.0 | GPL-2.0-or-later **com exceção** para bundles (o app empacotado não herda GPL) |
| pyinstaller-hooks-contrib | 2026.6 | Apache-2.0 |
| altgraph / pefile / pywin32-ctypes | 0.17.5 / 2024.8.26 / 0.2.3 | MIT / Apache-2.0 / BSD |
| Inno Setup 6 | 6.x | Licença própria (gratuita, uso comercial permitido) |
| Pillow | (ambiente de build) | HPND | Gerou o `packaging/atlas.ico` a partir da identidade oficial |

## Marca

Símbolo, wordmark e ícone: criação própria do projeto a partir de `docs/atlas-logo-reference.png`. Todos os direitos reservados ao titular (ver `LICENSE`).
