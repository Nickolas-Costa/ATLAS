# Manual de Teste — Atlas

Roteiro completo, botão por botão, sem pular nada. Serve para testar na mão
e para conferir que o teste automatizado (`tests/test_app_flows.py`) cobre
os mesmos fluxos.

## 1. Testes automatizados (rápido)

```powershell
# Todos os 18 testes (RAG + servidor + fluxos + contrato UI)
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

O que `test_jornada_completa_do_usuario` percorre, na ordem da interface:

| # | Botão/fluxo na UI | Endpoint testado | O que é conferido |
|---|---|---|---|
| 1 | Pílula de modo no topbar | `GET /api/meta` | versão SemVer, `llm_available`, `pdf_available` |
| 2 | Aba Documentos (vazia) | `GET /api/catalog` | catálogo começa vazio |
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
| 15 | Segurança | token errado / Host estranho | `401` / `403` |
| 16 | Servidor estático | `GET /`, `/js/app.js`, `/../config.py` | 200 na UI, `403` no traversal |

`UiContractTests` ainda garante que **todo `getElementById` do `app.js`
existe no `index.html`** e que não há `onclick` inline.

## 2. Roteiro manual na interface (sem pular nada)

Pré-requisito: `python app.py` (ou o `Atlas.exe`).

### Aba Buscar
1. **Atlas Search** (topo): digite `renda` (≥2 letras) → dropdown com
   “Documento correspondente” e “Ocorrências no texto”. Clique num item de
   documento → preenche a pergunta sozinho. Clique fora → dropdown fecha.
   Tecla `/` foca a busca de qualquer lugar.
2. **Sugestões** (4 pílulas): clique em qualquer uma → pergunta é enviada.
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
8. **Abas**: Buscar, Documentos, Ferramentas, Configurações (Coleções e
   Favoritos estão desabilitados com selo “Em breve”).
9. **Recentes**: clique numa conversa → histórico carrega (mensagens + última
   decisão + citações). **✕** exclui com confirmação; excluindo a atual, uma
   nova consulta começa.
10. **Nova consulta**: limpa tela e inspetor, cria sessão.
11. **Modo anônimo**: marcado → consultas não salvam histórico nem auditoria.
12. **Alternar tema** (rodapé): sol/lua, sincronizado com Configurações.
13. Pílulas `Local · offline` e `v…` (versão vem de `/api/meta`).

### Aba Documentos
14. Tabela com Categoria, Código, Título, Versão, Vigência, Trechos e Formato.
    Vazia: “Nenhum documento. Use Carregar amostras.”

### Aba Ferramentas
15. **Anexar documento**: preencha ao menos Categoria + Conteúdo →
    **Processar e substituir versão anterior** → barra 1/4→4/4 → mensagem com
    nº de trechos (+ aviso se removeu versão anterior). Repetir a mesma
    categoria **substitui** (purge) a anterior.
16. **Glossário operacional**: cartões sigla → definição.

### Aba Configurações
17. **Aparência**: segmentado Escuro/Claro (igual ao da sidebar).
18. **Privacidade e processamento**: modo, rede, telemetria e versão.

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
