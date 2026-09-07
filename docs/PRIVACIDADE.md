# Privacidade — Atlas

> Resumo: o Atlas roda **inteiro na sua máquina**, não envia nada para a internet e não tem telemetria.

## 1. Arquitetura local

- Servidor HTTP restrito a `127.0.0.1` (loopback), com token aleatório por execução.
- Banco SQLite, índice vetorial e documentos em **`%LOCALAPPDATA%\Atlas`** (fora da pasta de instalação, sobrevivem a atualizações).
- Zero telemetria, zero analytics, zero chamadas externas. A interface não carrega fontes, scripts ou imagens da internet.

## 2. O que fica gravado

- **Documentos e trechos** inseridos pelo usuário (biblioteca local).
- **Histórico de conversas** por sessão (lista “Recentes”).
- **Auditoria local** de consultas (`audit_logs`), para rastreabilidade.
- Com **Modo anônimo** ativado (`save_history: false`), nada é persistido: nem mensagens nem auditoria daquela consulta.

## 3. Apagar seus dados

- Para remover tudo: apague a pasta `%LOCALAPPDATA%\Atlas`.
- Desinstalar pelo Windows **não apaga** `%LOCALAPPDATA%\Atlas` de propósito (para não perder a biblioteca). Apague manualmente se desejar.
- A pasta `data/` do ambiente de desenvolvimento nunca é incluída no instalador.

## 4. Compartilhamento

Como não há conta nem nuvem, seus dados só saem da máquina se **você** copiar arquivos ou exportar conteúdo. Não envie o banco ou documentos para serviços públicos de análise sem antes remover dados sensíveis.
