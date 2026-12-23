# ATLAS — Design System

> **Source of Truth visual do projeto**
>
> Este documento consolida as decisões visuais do Atlas. Novas telas, componentes, estados, ícones, animações e materiais de marca devem partir destas regras, e não de decisões isoladas feitas durante a implementação.

**Status:** Base consolidada + rebrand aplicado
**Versão:** 1.0
**Data:** 2026-09-05 (rebrand Atlas aplicado em 2026-09-07, branch `redesign/atlas-v1.0.0`)

> **Logo oficial:** os SVGs em `ui/assets/` seguem `docs/atlas-logo-reference.png`
> (duas formas arqueadas complementares, deslocadas; gradiente
> `#3977E6 → #4C8DFF → #38BDF8`). O ICO do Windows versionado em
> `packaging/atlas.ico` é embutido no executável, atalhos e instalador.

---

# 1. Direção visual

O Atlas é uma ferramenta de orientação em meio à informação.

A linguagem visual deve transmitir:

**precisão + organização + descoberta + profundidade + confiança**

O produto deve parecer:

- moderno;
- profissional;
- tecnológico;
- maduro;
- discreto;
- memorável;
- confortável para uso diário.

O produto não deve parecer:

- uma startup genérica de IA;
- uma interface futurista;
- uma marca aeroespacial;
- um dashboard corporativo genérico;
- um conjunto de componentes visualmente desconectados.

## Princípio visual central

> **A interface deve chamar atenção para a informação, não para ela mesma.**

## Regra de coerência

> **Uma decisão visual nunca deve ser tomada isoladamente.**

Cor, tipografia, ícones, bordas, profundidade, movimento e marca devem compartilhar a mesma linguagem.

---

# 2. Marca e logo

## 2.1 Nome

A marca principal é:

**ATLAS**

Capacidades importantes podem utilizar a estrutura:

**Atlas + X**

Exemplos possíveis:

- Atlas Search;
- Atlas IA.

Isso não deve ser aplicado a toda pequena ferramenta.

---

## 2.2 Símbolo definitivo

O símbolo aprovado utiliza **duas formas arqueadas complementares**, deslocadas entre si, criando uma composição simples e reconhecível.

A construção permite múltiplas leituras sem depender de uma ilustração literal.

Conceitos representados:

- **orientação:** duas formas estabelecem direção e continuidade;
- **passagem:** o vazio central sugere uma abertura/caminho;
- **estrutura:** partes independentes formam um conjunto coerente;
- **relação:** o significado nasce da interação entre positivo e negativo;
- **descoberta:** o símbolo sugere acesso a algo além sem recorrer a mapa, globo ou bússola literal.

O símbolo não deve ser explicado visualmente com elementos adicionais. Sua força está na simplicidade.

### O símbolo NÃO representa literalmente

- um globo;
- uma bússola;
- uma nave;
- um portal de ficção científica;
- a letra A;
- uma rede neural;
- um documento.

---

## 2.3 Relação positivo / negativo

O espaço vazio faz parte da identidade.

A área negativa entre as duas formas não deve ser preenchida, contornada ou decorada.

Ao reproduzir o símbolo:

- preservar a abertura;
- preservar o deslocamento das duas formas;
- não aproximar as peças até formar um arco único;
- não transformar a abertura em fechadura, porta ou outro pictograma literal;
- não adicionar pontos, estrelas ou marcadores no interior.

---

## 2.4 Wordmark

O wordmark aprovado utiliza **ATLAS em caixa alta**, com desenho geométrico limpo e espaçamento amplo.

A versão visual aprovada possui personalidade própria e não deve ser reconstruída simplesmente digitando “ATLAS” com uma fonte parecida.

### Direção

- caixa alta;
- peso visual médio;
- geometria limpa;
- espaçamento respirado;
- sem aparência sci-fi;
- sem itálico;
- sem lettering excessivamente customizado.

### Importante

A tipografia do **wordmark da marca** e a tipografia da **interface** são sistemas diferentes.

A UI não deve imitar o desenho do logotipo em títulos, botões ou labels.

---

## 2.5 Lockups oficiais

Devem existir futuramente como assets vetoriais:

```text
atlas-symbol.svg
atlas-wordmark.svg
atlas-lockup-horizontal.svg

atlas-symbol-mono-white.svg
atlas-symbol-mono-black.svg

atlas-lockup-mono-white.svg
atlas-lockup-mono-black.svg

atlas-app-icon.svg
```

**Observação:** o conceito visual está aprovado, mas a arte-mestra vetorial ainda deverá ser reconstruída com geometria precisa antes de ser considerada um asset técnico definitivo.

---

## 2.6 Área de proteção

Usar como área mínima ao redor do símbolo:

**25% da altura total do símbolo.**

Exemplo:

```text
altura do símbolo = 100
clear space mínimo = 25
```

Nenhum texto, borda ou outro elemento visual deve entrar nessa região.

---

## 2.7 Tamanho mínimo

### Símbolo isolado

```text
16px — mínimo absoluto digital
20px — mínimo recomendado
24px+ — uso normal
```

### Símbolo + wordmark

```text
96px — largura mínima recomendada
```

Abaixo disso, utilizar preferencialmente o símbolo isolado.

---

# 3. Identidade cromática definitiva

O Atlas é **dark-first**, mas possui suporte completo a tema claro.

A cor de marca deve ser percebida como tecnológica e confiável, sem neon ou excesso de saturação.

---

## 3.1 Brand colors

### Atlas Blue

```text
Atlas Blue 50    #EEF4FF
Atlas Blue 100   #DBE8FF
Atlas Blue 200   #B8D0FF
Atlas Blue 300   #8EB4FF
Atlas Blue 400   #6A9BFF
Atlas Blue 500   #4C8DFF   ← principal
Atlas Blue 600   #3977E6
Atlas Blue 700   #2D61C2
Atlas Blue 800   #274F99
Atlas Blue 900   #233F73
```

`Atlas Blue 500` é a principal cor interativa e de identidade da interface.

---

## 3.2 Gradient da marca

O gradiente existe para **marca e momentos especiais**, não como linguagem generalizada da UI.

### Atlas Brand Gradient

```text
#3977E6 → #4C8DFF → #38BDF8
```

Direção recomendada:

```css
linear-gradient(135deg, #3977E6 0%, #4C8DFF 52%, #38BDF8 100%)
```

### Permitido em

- símbolo principal;
- splash/branding;
- onboarding;
- materiais promocionais;
- detalhes raros de destaque.

### Não utilizar em

- todos os botões;
- bordas de cards;
- textos comuns;
- backgrounds inteiros;
- respostas de IA;
- tabelas;
- estados semânticos.

O gradiente não é necessário para o logo funcionar. As versões monocromáticas são igualmente oficiais.

---

## 3.3 Mapa de cores 60 / 30 / 10

A interface distribui a cor em três papéis fixos:

| Papel | Proporção | Cor | Onde aparece |
|---|---|---|---|
| Principal | 60% | **Tinta Atlas**: superfícies navy (`--bg`, `--surface-*`) | canvas, sidebar, painéis, tabelas |
| Destaque | 30% | **Atlas Blue** + texto gelo (`--brand`, `--text-*`) | links, foco, seleção, navegação ativa, ícones |
| Quebra | 10% | **Âmbar** (`--accent`) | o que precisa chamar a atenção |

```text
--accent         escuro #FF8B3D   claro #E8661E
--accent-strong  escuro #FFA062   claro #D4560F   (hover)
--on-accent      escuro #0B121C   claro #0F1B2B   (texto sobre âmbar)
```

### O âmbar é permitido em

- **uma** ação primária por tela (`.btn-primary`: Enviar, Anexar documento, Converter e baixar);
- números de citação no chat e no inspetor;
- contadores (pílula dos colapsáveis);
- a linha em destaque da Home.

### O âmbar não é usado em

- texto corrido, títulos ou ícones decorativos;
- bordas de cards, faixas laterais ou fundos de seção;
- estados semânticos: alerta continua `--warning`, erro continua `--danger`.

Se uma tela tem dois botões âmbar, um deles deve ser secundário.

### Segunda cor: orientação (22/12/2026)

Navy e Atlas Blue têm o mesmo matiz; sozinhos deixavam a interface monocromática.
A **segunda cor** (`--accent2`) marca **onde a pessoa está**: item ativo da navegação
(fundo levemente tingido + ícone), aba selecionada do Mapa e etapa atual da Consulta.
O Atlas Blue continua com ação, link e foco; o âmbar continua com a ação principal.

| Opção | Escuro | Claro |
|---|---|---|
| Céu (padrão) | `#38BDF8` | `#0369A1` |
| Verde-petróleo | `#2BB5A8` | `#0F7A70` |
| Coral | `#EE8E70` | `#B8492E` |

Escolhida em Configurações → Aparência (`data-accent2` no `body`), em teste.
Não usar a segunda cor em texto corrido, bordas de card nem faixas laterais.

### Textura do fundo

O canvas atrás das telas (`.main-content::before`) pode ter uma textura fixa, que não
rola com o conteúdo; painéis continuam opacos por cima. Opções em Configurações:
**Curvas de nível** (padrão; `ui/assets/contours.svg` usado como máscara na segunda cor,
13% no escuro e 18% no claro), **Brilho** (dois gradientes radiais, azul e segunda cor),
**Pontos** (malha de 22 px) e **Liso**. É a única exceção à regra de "sem gradiente em
backgrounds" do §3.2.

---

# 4. Tema escuro

## 4.1 Backgrounds e superfícies

```text
Background       #0B121C
Surface 1        #101A27
Surface 2        #152131
Surface 3        #1C2A3D
Surface Hover    #213148
```

### Uso

**Background**  
Canvas principal. Os neutros são levemente tingidos de azul-marinho ("Tinta Atlas"), nunca cinza puro.

**Surface 1**  
Sidebar, painéis principais, containers integrados.

**Surface 2**  
Cards, inputs, resultados destacados, menus.

**Surface 3**  
Elementos elevados ou selecionados.

---

## 4.2 Texto

```text
Text Primary       #EEF2F7
Text Secondary     #B3BDCB
Text Muted         #8391A3
Text Disabled      #566479
Text Inverse       #15191D
```

---

## 4.3 Bordas

```text
Border Subtle      #1E2B3C
Border Default     #2A3A50
Border Strong      #3A4D66
```

Evitar borda em todos os componentes.

A borda deve representar:

- estrutura;
- separação;
- foco;
- estado.

Nunca apenas decoração.

---

# 5. Tema claro

```text
Background         #F4F6F9
Surface 1          #FFFFFF
Surface 2          #EEF2F7
Surface 3          #E4EAF2
Surface Hover      #DCE4EE

Text Primary       #0F1B2B
Text Secondary     #4A5768
Text Muted         #687588
Text Disabled      #A3AEBC

Border Subtle      #E3E8EF
Border Default     #D3DBE5
Border Strong      #B9C4D2

Brand Primary      #3977E6
```

O tema claro não deve ser uma inversão automática do tema escuro.

---

# 6. Cores semânticas

```text
Success            #45B982
Warning            #D9A441
Danger             #D85C5C
Info               #5B9CF6
```

Essas cores são reservadas para significado.

### Não usar

- verde como decoração;
- amarelo para chamar atenção sem motivo;
- vermelho como destaque genérico;
- roxo para representar IA.

---

# 7. IA e cor

A IA não possui uma cor própria.

**Atlas IA utiliza a linguagem visual do Atlas.**

Não criar:

- “roxo da IA”;
- rainbow gradient;
- glow;
- sparkles recorrentes;
- cards mágicos.

Quando uma ação usa IA, a diferença deve vir principalmente de:

- texto;
- contexto;
- ícone adequado;
- estado;
- fonte/citação.

---

# 8. Tipografia

## 8.1 Interface

Família principal:

**Inter**

Preferir a versão variável quando fizer sentido na distribuição do aplicativo.

### Pesos

```text
400 — Regular
500 — Medium
600 — Semibold
```

Evitar 700+ na interface normal.

---

## 8.2 Escala

```text
Display      32px / 40px / 600
H1           26px / 34px / 600
H2           22px / 30px / 600
H3           18px / 26px / 600

Body Large   16px / 24px / 400
Body         14px / 21px / 400
Body Small   13px / 19px / 400

Label        12px / 16px / 500
Caption      11px / 16px / 400
```

### Regra

Não aumentar títulos apenas para produzir sensação de modernidade.

Atlas é software de trabalho; informação útil possui prioridade sobre espaço decorativo.

---

## 8.3 Dados técnicos

Para:

- IDs;
- matrícula;
- códigos;
- caminhos;
- logs;
- trechos técnicos;

usar a stack do sistema:

```css
font-family: ui-monospace, "SFMono-Regular", Consolas, "Liberation Mono", monospace;
```

Não adicionar uma segunda família apenas para decoração.

---

# 9. Ícones

Família padrão:

**Lucide**

## 9.1 Linguagem

- outline;
- linecap arredondado;
- linejoin arredondado;
- aparência leve;
- nenhuma mistura arbitrária com ícones filled.

### Stroke

```text
16px → 1.5px
18px → 1.5px
20px → 1.6px
24px → 1.75px
```

Na prática, usar o stroke padrão mais próximo oferecido pela biblioteca de forma consistente.

---

## 9.2 Tamanhos

```text
16px — ações compactas / tabelas
18px — controles padrão
20px — navegação
24px — ações ou estados importantes
```

Acima de 24px somente em situações especiais.

---

## 9.3 Regras

Ícones devem representar:

- ação;
- estado;
- categoria;
- objeto;
- navegação.

Não utilizar ícone apenas para preencher espaço.

Não misturar Lucide com:

- Material;
- Font Awesome;
- Fluent;
- Phosphor;

sem decisão explícita de design.

Ícones proprietários podem existir apenas quando um conceito específico do Atlas não possuir representação adequada.

---

# 10. Geometria

O Atlas combina formas geométricas precisas com cantos moderadamente suaves.

A interface não deve ser:

- excessivamente arredondada;
- excessivamente quadrada;
- “fofa”;
- pesada.

---

## 10.1 Grid

Unidade base:

**4px**

Escala principal:

```text
4
8
12
16
20
24
32
40
48
64
```

O ritmo dominante deve ser:

**8 / 16 / 24 / 32**

---

## 10.2 Radius

```text
radius-xs      4px
radius-sm      6px
radius-md      8px
radius-lg      12px
radius-xl      16px
radius-full    9999px
```

### Aplicação

```text
Button           8px
Input            8px
Search           10–12px
Dropdown         10–12px
Card             12px
Panel            12px
Dialog           16px
Badge            full
Avatar           full
```

Não criar novos raios arbitrários por componente.

---

# 11. Bordas

Espessura padrão:

```text
1px
```

Bordas de foco podem utilizar:

```text
1px ou 2px
```

conforme o componente.

Evitar:

- bordas grossas sem significado;
- double borders;
- outlines decorativos;
- glow como substituto de foco.

---

# 12. Foco

O foco deve ser claramente visível.

Direção:

```css
outline: 2px solid #6A9BFF;
outline-offset: 2px;
```

Pode ser ajustado conforme o componente, mantendo contraste adequado.

Nunca remover foco apenas por estética.

---

# 13. Profundidade

A maior parte da profundidade do Atlas vem de:

1. mudança de superfície;
2. borda;
3. sombra somente quando necessário.

## Sombras

```text
Shadow SM
0 1px 2px rgba(0,0,0,.18)

Shadow MD
0 4px 12px rgba(0,0,0,.20)

Shadow LG
0 12px 30px rgba(0,0,0,.25)
```

### Uso esperado

- dropdown;
- popover;
- dialog;
- elementos realmente elevados.

Cards comuns não precisam de sombra.

---

# 14. Densidade

O Atlas é um aplicativo profissional com volume de informação relevante.

Default:

**Comfortable**

Listas e tabelas podem usar:

**Compact**

Não criar um terceiro modo de densidade até existir necessidade real.

---

# 15. Componentes — linguagem comum

Todos os componentes devem compartilhar:

- mesma família tipográfica;
- mesmos raios;
- mesma espessura de borda;
- mesma família de ícones;
- mesma hierarquia de superfícies;
- mesmos estados;
- mesma lógica de movimento.

---

# 16. Botões

## Primary

- Atlas Blue 500;
- texto branco;
- radius 8px;
- altura recomendada 36–40px;
- peso 500.

## Secondary

- Surface 2;
- texto primário;
- borda opcional estrutural.

## Ghost

- fundo transparente;
- Surface Hover no hover.

## Destructive

Utilizar `Danger` apenas para ação realmente destrutiva.

### Regra

Uma tela não deve possuir vários botões Primary competindo entre si.

---

# 17. Inputs

Altura padrão:

```text
36–40px
```

Características:

- Surface 2;
- Border Default;
- radius 8px;
- focus claramente visível;
- placeholder em Text Muted.

Inputs não devem possuir glow.

---

# 18. Busca e Home

Busca é uma capacidade central e deve ter destaque no hub inicial, sem
transformar a Home em uma tela de busca exclusiva.

A Home é um hub compacto de tarefas, não um painel de métricas. Ela apresenta
Busca, Biblioteca, Ferramentas e Matrícula com hierarquia clara. A busca deve
continuar acessível, rápida e keyboard-first como uma área própria.

Para fluxos de transformação de texto, usar uma composição direta **origem →
resultado**, com regras visíveis, resultado revisável e ação de copiar junto à
saída. Matrícula permanece acessível como ferramenta, sem substituir a
experiência global do produto.

Evitar:

- caixa gigantesca estilo chatbot;
- glow;
- gradiente;
- animação constante.

A experiência deve ser rápida e keyboard-first.

---

# 19. Cards

Não utilizar card para toda unidade de informação.

Preferência:

**lista + alinhamento + tipografia + superfície**

Cards devem representar uma unidade real:

- coleção;
- estado resumido;
- documento destacado;
- ferramenta;
- agrupamento funcional.

---

# 20. Documentos

A apresentação de documentos deve parecer editorial e técnica.

Prioridades:

1. título;
2. tipo/origem;
3. versão;
4. data;
5. status;
6. conteúdo;
7. fontes/citações.

Evitar transformar documentos em “AI cards”.

---

# 21. Citações

Citações são parte importante da identidade funcional do Atlas.

Devem possuir visual:

- discreto;
- clicável;
- consistente;
- técnico;
- confiável.

Exemplo conceitual:

```text
[1]
```

ou uma variante curta equivalente.

O Citation Inspector deve utilizar painel lateral e manter a fonte original em destaque.

---

# 22. Motion

## Princípio

> **Movimento explica mudança. Não enfeita a interface.**

Quanto mais frequente uma ação, menos movimento ela deve possuir.

### Tier 0 — imediato

- digitação;
- seleção por teclado;
- copiar;
- filtros frequentes;
- foco;
- navegação recorrente.

### Tier 1 — 120–180ms

- tooltip;
- menu;
- dropdown;
- pequenos estados.

### Tier 2 — 180–250ms

- drawer;
- dialog;
- Citation Inspector;
- mudança estrutural.

### Tier 3 — 250–400ms

Somente para processos significativos quando a animação ajuda a explicar a mudança.

## Implementação (23/12/2026)

Curvas em `styles.css`: `--ease-out` `cubic-bezier(0.16, 1, 0.3, 1)` para chegar,
`--ease-in` `cubic-bezier(0.4, 0, 1, 1)` para sair, `--ease-standard`
`cubic-bezier(0.2, 0, 0, 1)` para mudanças no lugar. Sair é sempre mais rápido que entrar.

| O quê | Como | Tempo |
|---|---|---|
| Foco e hover de campo | só cor de borda + anel nítido de 1px (`box-shadow: 0 0 0 1px`), sem brilho e sem deslocamento | 120ms |
| Botão pressionado | `scale(0.98)` no `:active` | 120ms |
| Abrir/fechar seção (`<details>`) | altura acompanha o conteúdo (`::details-content` + `interpolate-size`) e o conteúdo surge com opacidade; seta Lucide gira 90° | abre 240ms, fecha 180ms |
| Menu, toast | `atlas-rise` (sobe 6px + opacidade); toast sai com `atlas-leave` | 180ms / 120ms |
| Modal, diálogo, gaveta do inspetor, prévia expandida | entrada com opacidade + escala/deslize curto; saída mais curta | 240ms / 140–160ms |
| Troca de aba e de tela | instantânea (navegação recorrente, Tier 0); só o sublinhado da aba muda de cor | 120–180ms |

Regras:

- A altura das seções é a **única** animação de layout permitida: curta, só no clique,
  medida a 60 fps na maior seção do Mapa. O resto anima só `transform`, `opacity` e cor.
- Elemento que fica na tela (inspetor, prévia) anima pelo JS (`motion()` em `app.js`,
  Web Animations API): `@keyframes` de montagem reiniciam a cada troca de aba.
- Ícones de interface usados em CSS ficam em `ui/assets/` (a CSP só aceita `'self'`;
  `data:` é bloqueado).
- **Reduzir movimento:** nada desliza, escala, gira ou muda de altura; entradas viram
  só opacidade e as mudanças de cor continuam. A barra de progresso indeterminada para.

---

# 23. Motion proibido por padrão

Evitar:

- pulse infinito;
- hover scale universal;
- stagger em listas;
- springs exagerados;
- fade-in de toda a interface;
- animação de componentes estáticos ao montar;
- animação em ações keyboard-first.

`prefers-reduced-motion` é obrigatório.

---

# 24. Loading

Skeleton deve reproduzir a estrutura esperada.

Não utilizar shimmer indiscriminadamente.

### Preferência

Operação curta:

- feedback simples;
- spinner discreto quando necessário.

Operação longa:

- progresso explícito;
- etapas;
- porcentagem quando confiável.

Exemplo:

```text
Importando documento

✓ Leitura
✓ Extração
● Indexação
○ Finalização
```

---

# 25. Estados

Quando aplicável, componentes devem prever:

```text
Default
Hover
Focus
Active
Selected
Disabled
Loading
Success
Warning
Error
Empty
```

Operações assíncronas devem possuir feedback coerente.

---

# 26. Acessibilidade

Requisitos mínimos:

- WCAG AA como referência de contraste;
- navegação completa por teclado;
- foco visível;
- labels adequados;
- `aria-*` quando necessário;
- ordem de tabulação lógica;
- target sizes adequados;
- não depender apenas de cor;
- respeitar `prefers-reduced-motion`.

---

# 27. Assinatura gráfica

A identidade visual pode utilizar referências sutis a:

- orientação;
- coordenadas;
- recortes;
- relações;
- linhas de localização;
- estrutura.

Isso deve aparecer apenas em:

- branding;
- empty states selecionados;
- onboarding;
- visualizações de relações;
- materiais institucionais.

Não criar uma camada decorativa permanente sobre toda a interface.

As linhas onduladas utilizadas em outros projetos não fazem parte da identidade do Atlas.

---

# 28. Anti-Slop

## Não utilizar por padrão

```text
✕ gradiente roxo de IA
✕ neon
✕ glow
✕ glassmorphism generalizado
✕ blur decorativo excessivo
✕ partículas
✕ hologramas
✕ cérebro de IA
✕ estrela de “magic”
✕ circuito genérico
✕ cards para tudo
✕ bordas para tudo
✕ sombras para tudo
✕ ícones de famílias diferentes
✕ títulos gigantes
✕ animação em tudo
✕ dashboards cheios de números sem necessidade
✕ emojis como linguagem principal da UI
```

---

# 29. Design tokens — referência inicial

Estes tokens são framework-agnostic e podem ser adaptados à implementação.

```css
:root {
  /* Brand */
  --atlas-blue-50: #EEF4FF;
  --atlas-blue-100: #DBE8FF;
  --atlas-blue-200: #B8D0FF;
  --atlas-blue-300: #8EB4FF;
  --atlas-blue-400: #6A9BFF;
  --atlas-blue-500: #4C8DFF;
  --atlas-blue-600: #3977E6;
  --atlas-blue-700: #2D61C2;
  --atlas-blue-800: #274F99;
  --atlas-blue-900: #233F73;

  /* Dark */
  --background: #0E1114;
  --surface-1: #15191D;
  --surface-2: #1B2025;
  --surface-3: #22282F;
  --surface-hover: #262D34;

  --text-primary: #F2F4F5;
  --text-secondary: #B4BAC2;
  --text-muted: #7D858F;
  --text-disabled: #565D66;

  --border-subtle: #252B31;
  --border-default: #30373F;
  --border-strong: #414A54;

  /* Semantic */
  --success: #45B982;
  --warning: #D9A441;
  --danger: #D85C5C;
  --info: #5B9CF6;

  /* Radius */
  --radius-xs: 4px;
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-xl: 16px;
  --radius-full: 9999px;

  /* Spacing */
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 20px;
  --space-6: 24px;
  --space-8: 32px;
  --space-10: 40px;
  --space-12: 48px;
  --space-16: 64px;

  /* Motion */
  --motion-fast: 120ms;
  --motion-ui: 180ms;
  --motion-panel: 240ms;
}
```

O tema claro deve substituir tokens sem exigir componentes diferentes.

---

# 30. Regras para implementação

Antes de criar um novo padrão visual, verificar:

1. Já existe um componente equivalente?
2. O novo comportamento respeita os tokens?
3. Usa a família de ícones definida?
4. O raio está na escala?
5. A cor possui função real?
6. O movimento comunica alguma mudança?
7. Funciona em dark e light?
8. Funciona por teclado?
9. Funciona com reduced motion?
10. Parece Atlas ou parece um componente importado de outro produto?

---

# 31. Decisões fechadas

| Área | Decisão |
|---|---|
| Marca | ATLAS |
| Símbolo | duas formas arqueadas complementares |
| Wordmark | ATLAS uppercase geométrico customizado |
| Tema | dark-first + light completo |
| Brand color | Atlas Blue |
| UI accent | `#4C8DFF` |
| Gradient | restrito a branding/momentos especiais |
| IA | sem cor própria |
| UI Typeface | Inter |
| Ícones | Lucide outline |
| Grid | 4px |
| Radius principal | 8 / 12 / 16px |
| Borders | 1px, estruturais |
| Depth | superfícies antes de sombras |
| Motion | funcional e contido |
| Search | elemento central |
| Cards | uso moderado |
| Acessibilidade | requisito estrutural |

---

# 32. Decisões ainda abertas

Estas decisões não devem ser inventadas durante implementação sem revisão:

- reconstrução vetorial definitiva da logo;
- microajustes geométricos do símbolo;
- kerning final do wordmark;
- splash screen definitiva;
- ilustrações proprietárias, caso necessárias;
- estilo exato de gráficos/visualizações complexas;
- componentes especializados ainda não projetados;
- comportamento visual definitivo de funcionalidades de IA que ainda não existem.

---

# 33. Critério final

Quando uma decisão visual não estiver descrita neste documento, priorizar:

1. clareza;
2. legibilidade;
3. coerência;
4. confiança;
5. simplicidade;
6. acessibilidade;
7. eficiência;
8. personalidade;
9. estética decorativa.

> **Atlas deve parecer novo sem exigir que o usuário aprenda novamente como usar software.**
