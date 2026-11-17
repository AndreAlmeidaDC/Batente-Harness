# Surface: Shell, navegação e prontidão

- **ID:** S1
- **Mode:** Operate
- **Phase:** F0–F1 (fundação de todas as telas autenticadas)
- **Status:** alvo de replacement visual (world definido em `DESIGN.md`); preservar comportamento, permissões e contratos existentes

## Purpose
Fornecer o shell “Painel de comando calmo”: navegação por intenção, contexto da Empresa, faixa de prontidão e estados globais, com mínima densidade textual e máxima clareza acionável. É a base aplicada a toda a experiência autenticada.

## Scope (rotas / templates / áreas)
- **Layout base:** `interface_no_code/templates/base.html` (e parciais compartilhados), header/topbar, sidebar, área de conteúdo, mensagens (`django.contrib.messages`).
- **Aplica-se a:** todas as rotas autenticadas do namespace `interface_no_code` e páginas autenticadas integradas (MCP/A2A/plugins/ferramentas/skills/auditoria/observabilidade) que herdam o shell.
- **Fora do shell do produto:** `/admin/`, `/health/`, `/internal/*`, webhooks.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Sidebar recolhível agrupada por intenção: **Usar** (Início, Chat, Inbox, Operação/Agenda), **Construir** (Organograma/Colaboradores, Conhecimento), **Ativação** (trilha/prontidão), **Admin & Integrações** (Ajustes, Integrações, Pessoas & Acessos, Política, Auditoria/observabilidade conforme permissão) — colapsável, itens filtrados por papel/capacidade/escopo (`07`).
- Ícones Material Symbols + rótulo; modo ícone-only com tooltip acessível; badges de contagem (pendências/inbox/falhas) discretos e semânticos.
- Faixa/indicador de **prontidão da Empresa**: política, LLM, colaboradores, conhecimento/indexando, integrações, pendências da trilha — estados explícitos e acionáveis.
- Identidade de contexto: nome da **Empresa** (tenant) visível; linguagem pt-BR.
- Estados globais: vazio/carregando/erro/bloqueado consistentes (componentes base: IconButton+Tooltip, StatusChip, EmptyState, InlineAlert).

## Backend & data (`04`, `05`, `07`)
- `request.tenant` (TenantGatekeeper), `permissoes_ui.py` (`requerir_supervisor`, `requerir_tenant_admin`, escopos).
- **Criar/adaptar:** agregador de prontidão/trilha (contexto ou endpoint) consumido pelo shell/Início (`04` §2, §9).
- Gate `PoliticaIAGateMiddleware`: sem política ativa, redirect para `/politica-ia/` (exceto liberados) — comportamento preservado.
- Sem exposição de segredos; CSRF preservado.

## Accessibility & constraints
- Navegação por teclado, foco visível (`{colors.focus}`), aria em menus/colapsáveis/tooltips.
- Tooltip complementa, não substitui informação necessária; estado não depende só de cor.
- Responsivo: sidebar vira drawer/ícones em telas menores.
- Isolamento por tenant e validação server-side inegociáveis.

## References
- `DESIGN.md` (shell, Navigation/Buttons/Chips/Tooltips), mock (layout lateral + prontidão), `03` (shell), `04` §1, `06` F0/F1, `07`, `08`.
