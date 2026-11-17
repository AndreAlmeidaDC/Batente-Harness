---
name: Harness Base PME
description: Interface web super clean para operar colaboradores digitais por Empresa, com ativação guiada, organograma e agenda operacional.
colors:
  canvas: "#eef2f6"
  background: "#f5f7fa"
  surface: "#ffffff"
  surface-muted: "#f8fafc"
  ink: "#111827"
  muted: "#6b7280"
  line: "#e5e7eb"
  nav: "#0f172a"
  nav-muted: "#94a3b8"
  accent: "#0f766e"
  accent-soft: "#e6f4f1"
  success: "#059669"
  success-soft: "#ecfdf5"
  warning: "#d97706"
  warning-soft: "#fffbeb"
  danger: "#dc2626"
  danger-soft: "#fef2f2"
  focus: "#0f766e"
typography:
  display:
    fontFamily: "Hanken Grotesk, Inter, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: 1.2
  headline:
    fontFamily: "Hanken Grotesk, Inter, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.25
  title:
    fontFamily: "Hanken Grotesk, Inter, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.35
  body:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Inter, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "0.01em"
rounded:
  sm: "8px"
  md: "10px"
  lg: "12px"
  xl: "16px"
  2xl: "20px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  2xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.nav}"
    textColor: "{colors.surface}"
    rounded: "{rounded.xl}"
    padding: "10px 16px"
    typography: "{typography.body}"
  button-secondary:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.xl}"
    padding: "10px 16px"
    typography: "{typography.body}"
  icon-button:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.muted}"
    rounded: "{rounded.lg}"
    size: "40px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.2xl}"
    padding: "16px"
  chip:
    backgroundColor: "{colors.surface-muted}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "4px 8px"
    typography: "{typography.label}"
  tooltip:
    backgroundColor: "{colors.nav}"
    textColor: "{colors.surface}"
    rounded: "{rounded.sm}"
    padding: "8px 10px"
    typography: "{typography.label}"
---

# Design System: Harness Base PME

## Overview

**Creative North Star: "Painel de comando calmo"**

O sistema visual do redesenho trata a plataforma como um painel de comando sereno para operar uma Empresa de colaboradores digitais. A interface é **super clean**: pouca informação textual persistente, hierarquia clara, bastante espaço em branco e detalhes revelados no momento de necessidade (hover/foco/drill-down). Ícones carregam ação e estado; tooltips e painéis contextuais explicam sem poluir. A sensação é de controle, confiança e leveza operacional — adequada a PMEs que precisam de governança sem complexidade aparente.

O mundo visual privilegia superfícies claras, contornos suaves e um acento em verde-azulado profundo (`{colors.accent}`) usado com parcimônia para ação, foco e significado positivo/informativo, enquanto estados de sucesso, alerta e risco têm semântica própria. A navegação organiza por **intenção** (Usar, Construir, Ativação, Admin & Integrações) e a “prontidão da Empresa” permanece legível. O organograma e o colaborador (perfil tipo currículo) reforçam a analogia de equipe humana; a agenda (calendário mensal macro + operacional) traduz rotinas em visão compreensível.

**Key Characteristics:**
- **Super clean / low-noise:** densidade baixa, cards arejados, poucos elementos competindo por atenção.
- **Progressive disclosure:** tooltips, estados recolhidos (trace/avançado), Admin colapsável, detalhe por drill-down.
- **Estado explícito e acionável:** prontidão, pendências, falhas, política ativa e permissões sempre sinalizados com próximo passo.
- **Governança visível, não intrusiva:** selos/indicadores de Política de IA e kit de compliance integrados ao fluxo (especialmente na criação de colaborador).
- **Iconografia funcional:** Material Symbols como linguagem primária de navegação e status, sempre com rótulo/tooltip acessível.

## Colors

Paleta neutra fria com acento teal contido e semântica clara de estado. A cor apoia hierarquia e significado; nunca é o único canal de informação.

### Primary
- **Accent Teal** (`{colors.accent}` / #0f766e): ação principal contextual, links de ação, foco de elementos interativos, indicadores informativos/ativos e realces de “continuar/abrir”. Usar com moderação; preferir em ícones, texto de ação e detalhes, não em grandes áreas chapadas exceto CTAs pontuais.
- **Nav Ink** (`{colors.nav}` / #0f172a): navegação lateral, CTAs primários sólidos (ex.: continuar/criar) e tooltips. Comunica solidez e autoridade sem pesar o conteúdo.

### Neutral
- **Canvas** (`{colors.canvas}` / #eef2f6): fundo externo/estrutura da aplicação.
- **Background** (`{colors.background}` / #f5f7fa): área de conteúdo principal sob o shell.
- **Surface** (`{colors.surface}` / #ffffff): cartões, painéis, campos e superfícies elevadas.
- **Surface Muted** (`{colors.surface-muted}` / #f8fafc): fundos sutis de blocos internos, faixas e estados hover leves.
- **Ink** (`{colors.ink}` / #111827): texto principal e títulos.
- **Muted** (`{colors.muted}` / #6b7280): texto secundário, metadados, ícones inativos e descrições.
- **Line** (`{colors.line}` / #e5e7eb): bordas, divisores e contornos de cartões/campos.
- **Nav Muted** (`{colors.nav-muted}` / #94a3b8): texto/ícones secundários sobre navegação escura.

### Semantic
- **Success** (`{colors.success}` / #059669) sobre **Success Soft** (`{colors.success-soft}`): concluído, ativo, saudável, política ativa, execução ok.
- **Warning** (`{colors.warning}` / #d97706) sobre **Warning Soft** (`{colors.warning-soft}`): pendente, em andamento, indexando, item pulado/retomável, atenção.
- **Danger** (`{colors.danger}` / #dc2626) sobre **Danger Soft** (`{colors.danger-soft}`): falha, erro, bloqueio crítico.
- **Accent Soft** (`{colors.accent-soft}`): destaque informativo leve (chips, seleção sutil) sem competir com o acento sólido.

### Named Rules
**The Quiet-Accent Rule.** O acento (`{colors.accent}` / `{colors.nav}`) aparece em pontos de decisão e status-chave, não como decoração difusa. Em telas densas (operação/agenda), o neutro domina e a cor sinaliza.
**The State-Needs-Text Rule.** Sucesso, alerta e erro combinam cor + ícone + rótulo/tooltip; nenhuma ação crítica depende apenas de cor.

## Typography

**Display/Headlines:** Hanken Grotesk (fallback Inter, sans-serif)  
**UI/Body/Labels:** Inter (fallback system-ui, sans-serif)  
**Icons:** Material Symbols Outlined (não tipografia de conteúdo; alinhar tamanho ao contexto)

**Character:** tipografia utilitária e limpa — Hanken Grotesk confere personalidade contida a títulos e números-chave; Inter garante legibilidade em listas, formulários, tabelas compactas e metadados. Hierarquia por tamanho/peso/espaçamento, não por ornamento.

### Hierarchy
- **Display** (700, 1.5rem / 24px, line-height 1.2): títulos de tela/aba e momentos de entrada (ex.: “Ativação da Empresa”, “Início”).
- **Headline** (700, 1.25rem / 20px, line-height 1.25): títulos de seção e blocos principais (ex.: “Agenda de tarefas”, “Organograma & Colaboradores”).
- **Title** (600, 1rem / 16px, line-height 1.35): títulos de cartões, nomes de colaboradores/itens e rótulos de grupo.
- **Body** (400–600, 0.875rem / 14px, line-height 1.5): conteúdo padrão, descrições curtas, linhas de lista e ações textuais.
- **Label** (600, 0.75rem / 12px, line-height 1.4, leve tracking): metadados, chips, cabeçalhos de coluna, legendas e texto de tooltip.

### Named Rules
**The Tooltip-Is-Secondary Rule.** Tooltips usam Label/Body compacto sobre fundo escuro (`{colors.nav}`) e complementam; informações necessárias para concluir tarefas existem também em texto visível, rótulo ou detalhe.
**The Numbers-Breathe Rule.** KPIs e contadores usam peso forte (600–700) com rótulo pequeno separado, evitando blocos densos de texto.

## Layout

- **Estrutura:** shell com navegação lateral recolhível (ícone-only ↔ expandida) à esquerda, faixa superior de contexto/prontidão e área de conteúdo em canvas claro. Em telas menores, a navegação colapsa (drawer/ícones) e o conteúdo empilha verticalmente.
- **Grid de conteúdo:** largura contida no canvas com respiro generoso (padding 16–24px); cartões em grids responsivos (ex.: 2/3/4 colunas em desktop, 1–2 em mobile) com gaps de 12–16px.
- **Ritmo de espaçamento:** escala 4/8/12/16/24/32px. Mais espaço entre blocos/seções (16–24px) do que dentro de um cartão (8–12px). Cabeçalho de seção separado do conteúdo por 12–16px.
- **Densidade:** baixa por padrão. Listas (fila de atenção, próximas/recentes) usam linhas/cartões compactos porém arejados; o calendário mensal é macro (grade 7 colunas, células proporcionais com marcadores mínimos).
- **Responsividade:** desktop prioriza visão lado a lado (ex.: agenda + fila; organograma + perfil). Em largura reduzida: empilhamento, calendário pode reduzir para lista/semana operacional, sidebar vira sobreposição/ícones.

## Elevation & Depth

O sistema é **predominantemente plano com camadas tonais**. Profundidade vem de contraste de superfície (canvas → background → surface), bordas finas e separação espacial — não de sombras pesadas.

- **Superfícies:** cartões em `{colors.surface}` com borda 1px `{colors.line}` sobre `{colors.background}`; agrupadores internos em `{colors.surface-muted}`.
- **Elevação pontual:** sombras suaves apenas quando necessárias para sobreposição real (tooltip, popover, menu/dropdown), discretas e difusas (ex.: sombra ambiente curta de baixa opacidade).
- **Estado/foco:** foco visível por anel/contorno em `{colors.focus}` (accent) com offset; hover por leve mudança de fundo (`{colors.surface-muted}`) ou borda, sem “salto” de elevação.

### Named Rules
**The Flat-By-Default Rule.** Cartões e controles permanecem planos em repouso; sobreposições (tooltip/popover) podem flutuar levemente, mas a hierarquia principal é tonal e espacial.
**The Focus-Is-Visible Rule.** Todo controle interativo (botão-ícone, item de lista, célula de agenda, nó do organograma) tem estado de foco claro e acessível por teclado.

## Shapes

- **Cantos:** linguagem arredondada e amigável — controles e chips em 8–12px (`sm/md/lg`), cartões e painéis em 16–20px (`xl/2xl`), avatares/nós de status em círculo (`full`). Evitar cantos retos duros em elementos interativos principais.
- **Bordas:** 1px sólida `{colors.line}` como contorno padrão; bordas tracejadas apenas para affordances de criação/vaga (“+ adicionar”, slot vazio).
- **Silhuetas recorrentes:** pílulas/chips para status e contagens, ícone-botões quadrados arredondados, cartões amplos para blocos de conteúdo, nós circulares na trilha/organograma.
- **Iconografia:** ícones lineares (Material Symbols Outlined), tamanho consistente (18–22px inline, 28px+ em destaques), alinhados ao raio dos contêineres.

## Components

### Buttons
- **Shape:** cantos arredondados (`{rounded.xl}` para CTA primário, `{rounded.lg}` para secundário/ícone-botão).
- **Primary:** fundo `{components.button-primary.backgroundColor}` (`{colors.nav}`), texto `{components.button-primary.textColor}`, padding 10–16px, peso 600. Uso: ação principal do contexto (Continuar, Criar colaborador, Novo chat).
- **Secondary:** fundo `{colors.surface}`, borda 1px `{colors.line}`, texto `{colors.ink}`. Uso: ações alternativas (Retomar, Rever, Cancelar).
- **Icon Button:** 40×40px (`{components.icon-button.size}`), fundo surface ou transparente, ícone em `{colors.muted}` → acento/ink no hover/foco. Sempre com tooltip/rótulo acessível.
- **Hover / Focus:** leve escurecimento/clareamento de fundo ou realce de borda; foco com anel `{colors.focus}`. Sem animação exagerada.

### Chips / Badges (Status)
- **Style:** fundo semântico suave (`success/warning/danger/accent-soft/surface-muted`), texto correspondente, raio `{rounded.lg}`/`full`, tipografia Label.
- **State:** comunica pronto/ativo, em andamento/pendente/pulado, falha, informativo. Sempre acompanhado de ícone ou texto explícito (ex.: “publicada”, “2 pendentes”, “falha”).

### Cards / Containers
- **Corner Style:** `{rounded.2xl}` para cartões principais; `{rounded.xl}` para blocos internos.
- **Background:** `{colors.surface}` (cartão) ou `{colors.surface-muted}` (sub-bloco); borda 1px `{colors.line}`.
- **Shadow Strategy:** plana por padrão (ver Elevation).
- **Internal Padding:** 12–16px (compacto) a 20–24px (seções amplas).

### Tooltips / Popovers
- **Style:** fundo `{colors.nav}`, texto claro, raio `{rounded.sm}`, padding 8×10px, tipografia Label/Body pequeno; seta discreta. Largura máxima ~240px, quebra de linha.
- **Behavior:** surge em hover e foco, some ao sair/Esc; posicionamento evita sair da viewport. Usado para explicar ícones, métricas, dias da agenda, nós do organograma e etapas da trilha.

### Inputs / Fields
- **Style:** fundo `{colors.surface}`, borda 1px `{colors.line}`, raio `{rounded.lg}`, padding confortável (8–12px), texto Body.
- **Focus:** borda/anel em `{colors.focus}`.
- **Error / Disabled:** erro com borda/texto de apoio em `{colors.danger}` e mensagem acionável; desabilitado com opacidade reduzida e contraste preservado para leitura.

### Navigation (Sidebar)
- **Style:** barra em `{colors.nav}`, itens com ícone + rótulo (recolhível para ícone + tooltip), agrupados por seções (Usar, Construir, Ativação, Admin & Integrações).
- **States:** ativo com fundo/realce sutil e texto claro; inativo em `{colors.nav-muted}`; hover discreto. Badges de contagem (Inbox, pendências) pequenos e semânticos.
- **Mobile:** recolhida/drawer; acesso às mesmas áreas com prioridade para “Usar”.

### Agenda (Calendário mensal + lista operacional)
- **Calendar (macro):** grade 7 colunas, cabeçalho de dias da semana em Label muted, células proporcionais com número do dia e **marcadores pontuais** (dots) por status/tipo; “hoje” destacado por anel/fundo sutil. Hover/foco na célula abre tooltip com tarefas do dia.
- **Task list (operacional):** linhas/cartões compactos com ícone de tipo (CRON/e-mail/webhook/manual), nome, colaborador/área, horário/estado e ações ícone (executar, acompanhar, abrir detalhe). Faixa “hoje/próximas” e “recentes”.
- **Toggle de visão:** ícone-botões (mês/lista/semana futuro) em grupo compacto.

### Organograma
- **Structure:** árvore Empresa → áreas → colaboradores (avatares circulares) e vagas (tracejado). Conectores sutis em `{colors.line}`.
- **Nodes:** área como cartão leve; colaborador como nó circular com status (ativo/em execução/vaga) indicado por cor/ícone; tooltip com nome, cargo e resumo.
- **Actions:** `+ Área`, `+ Contratar colaborador` contextuais; mover/abrir perfil por interação direta.

### Perfil do Colaborador (Currículo)
- **Layout:** cartão/seções-ícone (Identidade, Objetivos, Competências, Ferramentas, Conduta, Modelo) em grid limpo; modo avançado recolhido.
- **Compliance block:** destaque fixo (fundo `success-soft`/borda suave) “Kit de Governança + Política de IA inclusos automaticamente ao criar”, com ícone de verificação e tooltip explicativo.
- **Validation:** erros inline, campos filtrados pela política com indicação de restrição quando relevante.

## Do's and Don'ts

Guardrails do redesenho, alinhados ao mock, à política de governança e às restrições do produto.

### Do:
- **Do** manter o layout super clean: priorizar espaços em branco, agrupar por intenção e revelar detalhe sob demanda (tooltip, expansão, drill-down).
- **Do** mostrar prontidão e pendências da Empresa de forma contínua (política, LLM, colaboradores, conhecimento/indexando, integrações, trilha).
- **Do** tratar o organograma como fonte da verdade e o colaborador como perfil/currículo, aplicando **Kit de Governança + Política de IA automaticamente** na criação.
- **Do** usar ícones Material Symbols com tooltip/rótulo acessível; combinar cor + ícone + texto para estados e ações críticas.
- **Do** oferecer visão macro (calendário mensal) e operacional (hoje/próximas/recentes) para tarefas, com caminho para detalhe/execução/trace.
- **Do** refletir na UI apenas opções permitidas pela política e pelo escopo/permissão do usuário; explicar bloqueios com ação de correção.
- **Do** preservar rastreabilidade e controle: aprovações, falhas, retry e auditoria acessíveis por contexto, sem poluir a tela principal.
- **Do** manter consistência responsiva e acessível (foco visível, teclado, contraste, `prefers-reduced-motion`).

### Don't:
- **Don't** expor todos os destinos/controles avançados no mesmo nível da navegação primária; evite menus densos permanentes.
- **Don't** depender só de hover/cor para transmitir informação necessária; tooltips enriquecem, não substituem conteúdo essencial.
- **Don't** criar fluxos paralelos de criação/gestão de colaborador que conflitem com o organograma unificado.
- **Don't** permitir que a UI sugira execução, integração ou capacidade sem política ativa, sem permissão ou sem configuração válida (o backend é fail-closed; a UI deve ser coerente).
- **Don't** enfraquecer compliance: não oferecer caminho para criar colaborador sem o pacote de governança/política aplicado.
- **Don't** introduzir sombras pesadas, gradientes decorativos ou ruído visual que reduzam a legibilidade do “painel calmo”.
- **Don't** inventar dados, garantias ou estados não suportados pelo sistema (métricas, certificações, resultados).
