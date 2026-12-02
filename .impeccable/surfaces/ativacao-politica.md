# Surface: Ativação da Empresa & Política de IA

- **ID:** S2
- **Mode:** Operate
- **Phase:** F0–F1 (habilitador; Política é etapa 1 obrigatória)
- **Status:** evolução de fluxo existente (canvas/publish/gate) para trilha guiada e resumível

## Purpose
Guiar o admin da Empresa a ativar o ambiente por uma trilha clara e retomável: **(1) Política de IA (obrigatória, gate)** → (2) conexão LLM/modelo → (3) estrutura/organograma → (4) capacidades opcionais (MCP/Skills/RAG) → (5) primeiro colaborador → (6) pronto para operar. “Pular” em etapas não bloqueantes registra pendência visível.

## Scope (rotas / templates / áreas)
- `/politica-ia/` (`politica_ia_detalhe`, `PoliticaIADetalheView`) e `/politica-ia/etapa/<etapa>/` (redirect compatível).
- Tela/fluxo de **trilha de ativação** (nova ou integrada) com stepper 1–6, CTAs continuar/pular/retomar e resumo de pendências/prontidão.
- Pós-publicação: retorno à trilha/ativação com resumo e opção de edição/republicação (respeitando impacto) — ver `04`.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Stepper/trilha com estados: concluída, em andamento, pendente, pulada (retomável); etapa 1 derivada de `PoliticaIA.ativo`.
- Política em canvas (10 seções) preservada funcionalmente; UX pode evoluir para visão resumo + edição rápida com prévia de impacto antes de republicar.
- Indicadores de pré-requisito/dependência entre etapas; mensagens acionáveis (ex.: “publique a política para liberar”, “conecte um modelo”).
- Prontidão e pendências visíveis no contexto da ativação.

## Backend & data (`04`, `05`, `07`)
- `interface_no_code/views_ia.py`, modelos `PoliticaIA`/`PoliticaIAHistorico`; `PoliticaIAGateMiddleware` (libera rotas de política/login/logout/health/static/media/admin) — **não enfraquecer**.
- Enforcement fail-closed dependente de política ativa (runtime: provedor, tools, A2A, plugins, skills) — independente da UI.
- **Criar:** persistência do estado da trilha por tenant (etapas 2–5), agregador de prontidão; reconciliar com sinais determinísticos.
- Publicação e edição sensíveis: restringir a perfis autorizados (típico admin da Empresa) conforme `07`.

## Accessibility & constraints
- Formulários longos navegáveis por teclado, foco visível, erros inline/por seção e âncoras claras; sem perda silenciosa de progresso.
- Sem prometer liberação sem política ativa/modelo válido.

## References
- `docs/politica-ia-canvas-e-enforcement.md`, mock (aba Ativação), `02` (fluxo ativação), `03`, `04` §2, `05` (política/gate), `06` F0/F1, `07`, `08`.
