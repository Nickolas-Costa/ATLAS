# Manual de Teste — Atlas

Roteiro completo, botão por botão, sem pular nada. Serve para testar na mão
e para conferir que o teste automatizado (`tests/test_app_flows.py`) cobre
os mesmos fluxos.

## 1. Testes automatizados (rápido)

```powershell
# Todos os 41 testes (RAG + servidor + fluxos + contrato UI + sintaxe JS)
python -m unittest discover -s tests -v

# Só a jornada completa do usuário
python -m unittest tests.test_app_flows -v
```

Os testes usam pastas temporárias (`ATLAS_DATA_DIR` isolado): **nunca tocam**
nos seus dados reais em `%LOCALAPPDATA%\Atlas`.

> **Solução de problemas:**
> - `ModuleNotFoundError: No module named 'config'` → rode sempre da raiz do
>   projeto (`cd Atlas`) ou use `python -m unittest discover -s tests`.
>   Os testes já incluem fallback de caminho, mas a raiz continua sendo o
>   ponto de partida oficial.
> - Interpretador errado no VS Code (`...uv\python\... não reconhecido`) →
>   `Ctrl+Shift+P` → *Python: Select Interpreter* → escolha o Python 3.14 com
>   as dependências instaladas.
> - **Nenhum botão da UI responde** → causa raiz típica é `SyntaxError` no
>   `ui/js/app.js` (o script inteiro morre no parse). Confira com
>   `python -m unittest tests.test_ui_syntax -v` e, se preciso, rode a prova
>   real: suba o app e abra num Edge headless conferindo `Uncaught` no log.

O que `test_jornada_completa_do_usuario` percorre, na ordem da interface:

| # | Botão/fluxo na UI | Endpoint testado | O que é conferido |
|---|---|---|---|
| 1 | Pílula de modo no topbar | `GET /api/meta` | versão SemVer, `llm_available`, `pdf_available` |
| 2 | Aba Documentos (fixture isolada) | `GET /api/catalog` | cenário de teste começa sem documentos |
| 3 | **Carregar amostras** | `POST /api/load-samples` | ≥3 docs (ZIP + RTFs + TXT) |
| 4 | Tabela + filtro Biblioteca | `GET /api/catalog` | Habitação SBPE, Rendas… |
| 5 | Atlas Search (topbar) | `GET /api/instant-search?q=` | matches primários/snippets |
| 6 | **Nova consulta** | `POST /api/new-session` | `session_id` criado |
| 7 | **Consultar** | `POST /api/query` | decisão final + citações |
| 8 | Clicar conversa em Recentes | `GET /api/chat-messages` | 2 mensagens (pergunta+resposta) |
| 9 | Auditoria (sem tela, gravada) | `GET /api/audit` | log registrado |
| 10 | Glossário (Ferramentas) | `GET /api/glossary` | sigla `MN` presente |
| 11 | **Anexar documento** | `POST /api/upload-category` | `status: success`, chunks > 0 |
| 12 | Consultar com filtro | `POST /api/query` + `friendly_filter` | `is_grounded`, citação com “42” |
| 13 | Modo anônimo | `POST /api/query` + `save_history: false` | nada persiste (mensagens e auditoria iguais) |
| 14 | ✕ Excluir conversa | `POST /api/delete-session` | lista de sessões vazia |
| 17 | Glossário +/✎/✕ | `POST /api/glossary/add|update|delete` | ciclo completo + duplicada/excluir 2x rejeitam |
| 18 | Anexo de arquivo real | `POST /api/upload-category` + `content_b64` | sucesso; `.exe` e base64 inválido rejeitam |
| 19 | Consulta vazia | `POST /api/query` em branco | `400`, auditoria intacta |
| 20 | Conversas vazias | `POST /api/prune-sessions` + listagem | sessão sem mensagem some |
| 21 | Viewer + excluir doc | `GET /api/document` + `POST /api/delete-document` | trechos com `chunk_id`; some do catálogo |
| 22 | Notas no anexo | upload com `notes`/`keywords` | seção “Observações do usuário” citável |
| 23 | Modelos HF | `POST /api/open-models-page` | `{"status": "opened"}` |
| 24 | Sintaxe do JS | `tests/test_ui_syntax.py` | trava regressão de `SyntaxError` fatal |
| 25 | Normalizador de matrícula | `POST /api/tools/normalize-matricula` | transliteração, ocorrências removidas e pontuação aparada |
| 15 | Segurança | token errado / Host estranho | `401` / `403` |
| 16 | Servidor estático | `GET /`, `/js/app.js`, `/../config.py` | 200 na UI, `403` no traversal |

`UiContractTests` ainda garante que **todo `getElementById` do `app.js`
existe no `index.html`** e que não há `onclick` inline.

> A fixture automatizada começa vazia. No app desktop, `app.py` carrega duas
> amostras de demonstração na primeira abertura quando a biblioteca ainda está
> vazia; elas não são documentos fornecidos pelo usuário.

## 2. Roteiro manual na interface (sem pular nada)

Pré-requisito: `python app.py` (ou o `Atlas.exe`).

### Home hub
1. Confirme que o app abre em **Início**, sem redirecionar para outra aba
   depois que as sessões recentes carregam.
2. Confira os destinos (o **Mapa** em destaque; aba logo após Início):
   **Buscar e compreender**, **Organizar
   documentos**, **Usar ferramentas** e **Normalizar matrícula**.
3. Use cada card e confirme que ele abre a área correspondente. O botão
   **Buscar na base** também deve abrir Buscar.
4. Verifique que a Busca permanece destacada como caminho principal e que a
   Home não exibe estatísticas ou dados inventados.

### Aba Mapa
(Detalhes em `docs/MAPA.md`.)
1. **Consulta**: informe renda, região, cotista e município/célula; confira
   faixa, taxa normal/cotista, limite do imóvel e status (confirmada / do
   usuário / pendente). Teste as fronteiras 2.160,00 / 2.160,01 / 9.600,01 /
   13.000,01 (acima do teto indica SBPE).
2. **Regras (editor)**: altere uma taxa, informe nota e salve; o item passa a
   "do usuário". Faixas sobrepostas ou taxa negativa devem bloquear o salvar
   com erro inline.
3. **Histórico**: veja o diff entre versões e restaure uma; a restauração cria
   nova versão (nenhuma some). "Restaurar padrão" também.
4. **Municípios**: adicione/edite/exclua; sobrevivem a "Restaurar padrão".
5. **Materiais / Guia**: ajuste título, blocos, região e célula; a prévia A4
   atualiza; **Imprimir / Salvar PDF** gera A4 paisagem igual à prévia, com
   regras pendentes marcadas e rodapé com data e aviso legal.
6. **Offline**: sem rede, o Mapa funciona igual (sem CDN/fontes remotas).
7. **Marca ausente**: sem `%LOCALAPPDATA%\Atlas\brand`, a prévia avisa e o
   guia sai sem logo e com fonte do sistema; **Abrir pasta da marca** abre a
   pasta; com `caixa-logo.svg|png` e `parceiro-logo.svg|png` os logos aparecem.

### Ferramenta: Matrícula
1. Cole o texto recebido em **Texto de entrada**.
2. Clique **Normalizar** ou pressione `Ctrl+Enter`. Confira no painel de
   resultado o texto transformado e a quantidade/tipos de caracteres
   ajustados ou removidos.
3. Revise ou edite o resultado e clique **Copiar resultado**. Alterar a entrada
   depois de normalizar limpa a saída antiga, evitando copiar uma versão
   obsoleta. **Limpar** apaga os dois campos.
4. **Organizar com IA local** fica recolhido e é opcional; confira a mensagem
   de preservação e revise o texto antes de copiar.

### Aba Buscar
1. **Atlas Search** (topo): digite `renda` (≥2 letras) → dropdown com
   “Documento correspondente” e “Ocorrências no texto”. Clique num item de
   documento → preenche a pergunta sozinho. Clique fora → dropdown fecha.
   Tecla `/` foca a busca de qualquer lugar.
2. **Topbar (direita)**: botão de tema e switch **Anônimo**. O switch só
   afeta consultas e nada salva dessas consultas; **Carregar amostras** fica
   em Documentos.
3. **Inspetor como gaveta**: botão `>` no cabeçalho oculta o inspetor (mais
   espaço pro chat); botão **Inspetor** reabre. Estado persiste.
4. **Quadro de decisão**: **não aparece** até a primeira resposta; depois,
   pode minimizar/ocultar pelo `v` no cabeçalho (persiste).
5. **Sugestões** (4 pílulas): clique em qualquer uma → pergunta é enviada
   (a sessão é criada só agora — vazia nunca é salva).
3. **Filtro Biblioteca** (`Todas as categorias vigentes`): selecione uma
   categoria → próximas consultas filtram nela.
4. **Switch IA local**: desligado = resposta extrativa rápida; ligado = tenta
   o modelo local (seção 4). O texto ao lado mostra o modo real; sem modelo,
   o switch desabilita com aviso.
5. **Pergunta + Consultar** (ou `Enter`): mensagem do usuário aparece,
   “Consultando…” carrega, resposta chega com citações no inspetor e decisão
   no quadro. `Shift+Enter` quebra linha sem enviar.
6. **Quadro de decisão final**: confira o texto e use **Copiar** (vira
   “Copiado” por 1,6 s). Com quadro vazio, mostra alerta.
7. **Inspetor de citações** (direita): cada card mostra documento, relevância
   %, versão, item, página e trecho. Sem resultado: “Nenhum documento aplicável”.

### Sidebar
8. **Abas**: Início, Buscar, Documentos, Ferramentas, Matrícula,
   Configurações, **Auditoria**. Início é um hub compacto; Matrícula continua
   como ferramenta de apoio. Nova consulta, sugestões e resultados levam para
   a Buscar. **Nova consulta**,
   sugestões e resultados de busca **levam para a Buscar** se você estiver
   em outra aba.
8b. **Recolher sidebar** (seta no topo): vira trilho de ícones (tudo segue
    acessível); clique de novo para expandir. Persiste.
9. **Recentes**: clique numa conversa → histórico carrega (mensagens + última
   decisão + citações). **✕** exclui com confirmação interna; excluindo a atual,
   a tela limpa sem criar sessão vazia.
10. **Nova consulta**: limpa tela, inspetor e decisão (a sessão no servidor só
    nasce na primeira pergunta).
11. Pílulas `Local · offline` e `v…` (versão vem de `/api/meta`). Tema e
    Anônimo ficam no **topbar** (item 2).

### Aba Documentos
14. Botão **Anexar documento** abre o painel na mesma aba. Anexe via
    **clique (.txt/.pdf/.docx/.xlsx/.zip…)** ou **arraste o arquivo para
    qualquer lugar do app** (overlay “Solte para anexar” → vai para o
    formulário com categoria/código pré-preenchidos). **PDF anexado troca o
    texto integral por Observações + Palavras-chave** (viram seção citável).
    Se falhar, a mensagem de erro real aparece (nunca `undefined`).
14b. Tabela agora tem **Ver** (abre o visualizador no chat, no trecho exato
    quando vindo de citação), **Substituir** (abre o anexo pré-preenchido) e
    **Excluir** (com confirmação).

### Aba Ferramentas
15. **Glossário editável** (largura total): **Adicionar sigla** (sigla +
    definição), **Renomear / alterar** inline por cartão, **Excluir** com
    confirmação interna (sem popup nativo).
15b. **Verificador de ocupação**: digite a descrição, filtre Todas/Formal/
    Informal → **Verificar ocupação** mostra top-3 com confiança e motivo.
    A lista fica **recolhida** (Formais e Informais abrem separado, com
    contagem); formulário de adição atrás de botão; **Restaurar lista padrão**
    apaga só as suas e repõe as oficiais. A lista oficial (302 itens) vem
    pré-carregada na primeira execução.
15c. **Conversor de Documentos**: escolha documento ou cole texto e baixe no
    formato desejado. A normalização de matrícula está disponível em sua
    própria área e também pelo hub inicial.
16. Citações têm número **[1][2][3]**, barra de relevância e botão
    **Ver trecho no documento** (abre o visualizador no chat, rolado até o
    trecho, com botão **Chat** para voltar).

### Aba Configurações
17. **Aparência**: segmentado Escuro/Claro (igual ao botão do topbar).
18. **IA local**: mostra modelo detectado e estado; **Usar IA local por
    padrão** liga o switch de resposta automaticamente; **Baixar modelo
    (.gguf)** abre o Hugging Face no navegador; clicar no **caminho da pasta**
    abre o Explorer direto nela (é só soltar o `.gguf` lá e reiniciar).
19. **Manutenção local** (veio de Ferramentas): **Excluir conversas vazias**.
20. **Privacidade e processamento**: modo, rede e versão (sem itens decorativos).

### Aba Auditoria
21. Tabela somente leitura (data, pergunta, confiança, fundamentada, tempo).
    Anônimo não registra; botão **Atualizar** recarrega.

## 3. Massa de teste pronta (copiar e colar no upload)

- **Categoria:** `Manual de Teste Zebra`
- **Código:** `MANUAL_ZEBRA`
- **Rótulo:** `v1-teste` — **Vigência:** `2026-01-01`
- **Conteúdo:**

```text
O limite máximo do coeficiente ZEBRA é de 42% para operações de teste.
MANUAL DE TESTE ATLAS
Item 7.3 do Manual de Teste Zebra: toda operação acima de 42% exige aprovação da alçada superior de testes.
```

Perguntas esperadas (com filtro `Manual de Teste Zebra`):

| Pergunta | Resposta esperada |
|---|---|
| `Qual o limite do coeficiente ZEBRA?` | Fundamentada, citação do manual, decisão com “42%” |
| `Coisa que não existe em lugar nenhum xyz` | “não se apresenta expressamente…”, `is_grounded: false`, sem citações |

## 4. Como adicionar IA local (modelo GGUF)

O switch **IA local** só funciona com um modelo instalado. Sem ele, o app
avisa “Modelo local ausente — extrativo” e desabilita o switch.

### Passo a passo
1. **Instale o suporte** (desenvolvimento):
   ```powershell
   .venv\Scripts\python -m pip install llama-cpp-python
   ```
   > No `.exe` distribuído, o `llama-cpp` faz parte do **pacote de IA
   > separado** (não vem na edição Core leve) — ver plano de release.
2. **Baixe um modelo GGUF quantizado** (exemplos pequenos para teste,
   `Q4_K_M`): `Qwen2.5-3B`, `Llama-3.2-3B` ou `Phi-3-mini` em sites como
   Hugging Face (pastas de `bartowski` costumam ter os `.gguf` prontos).
   Para máquina fraca, prefira modelos **≤ 4B parâmetros**.
3. **Coloque o `.gguf`** em `%LOCALAPPDATA%\Atlas\models\`
   (crie a pasta se não existir). Apenas **um** arquivo: o app usa o
   primeiro `.gguf` encontrado.
4. **Reinicie o app** (o modelo carrega na inicialização; observe o log em
   `%LOCALAPPDATA%\Atlas\logs\atlas.log`).
5. **Confirme**: a pílula no topbar e `/api/meta` passam a mostrar
   `"llm_available": true`; o switch **IA local** habilita.
6. Ligue o switch e consulte: a resposta vem do modelo, **sempre** com as
   citações dos trechos (a IA nunca é a fonte — a fonte é o documento).

### Solução de problemas
- Switch desabilitado → sem `.gguf` na pasta ou app não reiniciado.
- Resposta extrativa mesmo ligado → `llama-cpp-python` não instalado
  (o log mostra “motor analítico estruturado”).
- Lentidão/travamento → modelo grande demais para a máquina; troque por
  um menor ou use `Q4_0`.
