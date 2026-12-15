# Plano do atualizador in-app

> **Status: implementado no código; distribuição e instalação ainda pendentes.**
> O escopo abaixo é para a edição
> Windows instalada pelo `Atlas-Setup-<versão>-x64.exe`. O código-fonte, o
> executável standalone e builds de desenvolvimento não devem se atualizar
> sozinhos.

## Objetivo

O Atlas deve consultar a release estável mais recente do repositório oficial,
avisar quando houver uma versão nova, baixá-la e instalá-la automaticamente
sem exigir que a pessoa procure ou execute o instalador. A verificação deve
acontecer em background, diariamente e pouco depois da abertura do app.

A atualização não pode bloquear a abertura, interromper uma consulta, encerrar
o Atlas à força ou apagar dados do usuário.

## Comportamento implementado

- Cerca de 15 segundos após abrir, verificar se já se passaram 24 horas desde
  a última tentativa. Se sim, iniciar a verificação em background; oferecer
  também **Verificar agora** em Configurações.
- Consultar apenas releases estáveis publicadas, comparar versões SemVer e
  nunca instalar uma versão igual ou mais antiga. Releases draft e prerelease
  ficam de fora.
- Com atualização automática ativada por padrão, baixar e validar o instalador
  sem interromper o trabalho. Preparar sua execução para depois que o app for
  fechado normalmente; permitir **Adiar atualização** quando ela estiver
  agendada. Não matar o processo nem descartar trabalho para atualizar.
- Exibir versão instalada, versão disponível, estado, data da última
  verificação e resultado de erro compreensível. Permitir desativar atualizações
  automáticas e fazer uma verificação manual.
- Uma falha de rede, API indisponível, assinatura inválida ou download
  incompleto deve manter a versão atual e oferecer nova tentativa. Nunca
  apresentar uma atualização inválida como instalada.

## Origem e publicação

- Consultar somente
  `https://api.github.com/repos/Nickolas-Costa/ATLAS/releases/latest`, sem
  token ou credencial no cliente. Usar `ETag`/`If-None-Match` quando possível.
- Aceitar somente uma tag estável `vX.Y.Z` e o asset com nome esperado
  `Atlas-Setup-X.Y.Z-x64.exe`. A tag não pode ser igual ou inferior à versão
  instalada.
- Exigir o `digest` SHA-256 publicado pela API oficial de Releases do GitHub e
  comparar tamanho e hash do arquivo completo. Como as releases atuais não
  estão assinadas e não há identidade de certificado configurada, o digest
  autenticado pela conexão HTTPS com `api.github.com` é a raiz de confiança.
  Authenticode inválido é rejeitado; `NotSigned` só é aceito quando o digest
  oficial confere. Isso protege contra corrupção e redirecionamentos, mas não
  contra comprometimento da conta/repositório ou da infraestrutura do GitHub.
- O cliente deve aceitar somente o repositório oficial e HTTPS. Não oferecer
  uma rota que baixe ou execute uma URL arbitrária recebida da interface.

## Arquitetura

1. Criar um módulo Python de atualização responsável por consultar metadados,
   comparar versões, baixar para uma área temporária de `%LOCALAPPDATA%\Atlas`,
   conferir tamanho/checksum/assinatura e registrar estado local sem dados
   pessoais.
2. Executar a verificação em background depois da inicialização. O app local
   expõe o estado à interface por rotas autenticadas no servidor loopback; a
   página não acessa o GitHub diretamente.
3. Configurações contém a seção **Atualizações**, com estado e verificação
   manual, opção para atualização automática e ação para adiar uma instalação
   agendada.
4. Usar um helper separado do processo principal para aguardar o encerramento
   normal do Atlas e iniciar o instalador validado em modo silencioso, sem
   elevação de privilégios. O atualizador só deve aceitar o asset e o caminho
   de instalação esperados.
5. Preservar `%LOCALAPPDATA%\Atlas`: banco, documentos, modelos, histórico e
   configurações permanecem fora da pasta substituída pelo instalador, como
   já ocorre no setup atual.

## Status e pendências

### 1. Preparar releases confiáveis

- O workflow valida tag/`VERSION` e publica o asset Inno Setup com o nome
  esperado. A API do GitHub fornece o SHA-256 do asset; assinatura Authenticode
  segue opcional até existir um certificado oficial e estável.

### 2. Verificação de versão

- Implementadas comparação SemVer, leitura da release estável, cache HTTP por
  ETag e limite de uma tentativa automática por dia.
- O estado e as preferências ficam em `%LOCALAPPDATA%\Atlas\update-state.json`.
- Testes cobrem versões válidas/prerelease e respostas com digest correto ou
  incorreto. Ainda faltam casos de rede/API e validação em Windows.

### 3. Interface e download seguro

- Implementadas rotas autenticadas para consultar estado, verificar versão,
  alterar preferência, baixar e adiar; não existe rota genérica de execução.
- A interface informa versão, estado, última verificação e erros sem bloquear
  o uso do Atlas.
- O download usa arquivo temporário, limite de tamanho e digest SHA-256 oficial;
  qualquer assinatura Authenticode inválida é rejeitada.
- Testes cobrem digest incompatível. Interrupção, espaço insuficiente e
  instalação real continuam pendentes de validação Windows.

### 4. Aplicação da atualização

- Empacotar o helper no instalador por usuário e coordenar a saída normal do
  Atlas antes de executar o setup.
- O setup usa `CloseApplications=no`; se o app voltar a abrir durante a
  instalação, não será encerrado à força e o setup poderá falhar sem atualizar.
- O helper espera o encerramento do processo original, revalida o hash e inicia
  Inno Setup sem elevação. Ainda falta validar falha/interrupção e recuperação
  do setup em uma máquina Windows limpa antes de uma distribuição ampla.
- Não reiniciar o app sem aviso, não alterar dados locais e não tentar
  downgrade.

### 5. Distribuição gradual

- Validar em máquina Windows limpa e em instalação existente com documentos,
  histórico e modelo local.
- Verificação/download automáticos e agendamento após o fechamento normal estão
  implementados. A instalação desta versão local e os testes de recuperação
  ainda dependem de um instalador disponível e de validação Windows.
- Atualizar a documentação de privacidade: o app continuará local-first, mas
  consultará o GitHub para versões quando a opção estiver ativada. Nenhum
  documento, consulta, histórico ou identificador pessoal deve ser enviado.

## Critérios de aceite

- A verificação diária começa alguns segundos após abrir e nunca atrasa a
  inicialização ou o uso offline.
- Nenhum asset é executado sem versão permitida, URL oficial e digest SHA-256
  publicado pelo GitHub; assinatura inválida é rejeitada.
- Uma versão nova é baixada sem ação manual; a instalação é agendada para uma
  saída normal, com opção de adiar, e não interrompe tarefas em andamento.
- Instalações existentes atualizam sem privilégios de administrador e
  preservam os dados em `%LOCALAPPDATA%\Atlas`.
- Falhas de rede, validação ou setup deixam o app utilizável na versão
  instalada e informam o estado real.
- Testes automatizados cobrem comparação de versão, estados de rede,
  validação de pacote e rotas; testes em Windows validam o instalador, o helper
  e a persistência dos dados.

## Dependências e limites atuais

- O workflow pode assinar Authenticode quando `WINDOWS_CERTIFICATE_BASE64` e
  `WINDOWS_CERTIFICATE_PASSWORD` estão configurados; hoje esses secrets não
  estão disponíveis, portanto o digest oficial do GitHub é obrigatório.
- O setup Inno instala por usuário, usa `CloseApplications=no` e mantém os
  dados fora de `{app}`. Helper, verificação diária, download, validação,
  endpoints locais e interface estão implementados.
- O escopo inicial é Windows x64 e releases estáveis do instalador Inno. Outros
  canais e plataformas ficam fora até existir um processo de publicação
  equivalente.
- A release legada 0.5.2 não oferece o asset esperado
  `Atlas-Setup-X.Y.Z-x64.exe`; o atualizador informa a incompatibilidade e não
  tenta instalar `Atlas-Standalone.exe` nem `Atlas.zip`. A versão 0.5.3 será a
  primeira release com o instalador esperado pelo atualizador.
