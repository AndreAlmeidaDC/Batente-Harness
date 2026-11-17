# Surface: Início (painel de comando)

- **ID:** S3
- **Mode:** Operate
- **Phase:** F2
- **Status:** redesign da home/dashboard pós-configuração

## Purpose
Dar ao usuário, ao entrar na Empresa, uma visão imediata do que importa: prontidão/pendências, o que precisa de atenção, e atalhos para as ações mais frequentes (chat, contratar colaborador, aprovações, conhecimento), com mínimo ruído.

## Scope (rotas / templates / áreas)
- `/` (`interface_no_code:home`, `views/dashboard.py`), `templates/interface_no_code/home.html`.
- Componentes: checklist/onboarding contínuo, KPIs, cartões de atalho, “precisa de você”/fila resumida, resumo de atividade recente.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Bloco de prontidão da Empresa (política, LLM, colaboradores, conhecimento, integrações, trilha) com CTAs contextuais.
- Atalhos primários: novo chat (com colaborador), contratar colaborador, ver aprovações/inbox, enviar conhecimento.
- “Precisa de você”: agregação priorizada (aprovações, falhas de chat, falhas de tarefa, eventos relevantes) com drill-down.
- KPIs e resumos enxutos; estados vazios/erro acionáveis (ex.: sem colaborador → contratar; sem LLM → configurar).

## Backend & data (`04`, `05`, `07`)
- Reuso de métricas/consultas existentes em `dashboard.py`; **criar** agregação de fila de atenção e consumir prontidão/trilha (`04` §3, §5).
- Dados sempre escopados por `request.tenant` e, quando aplicável, pelo escopo do usuário.
- Recentes/favoritos: derivar de sessões; preferência de favoritos opcional (`04`).

## Accessibility & constraints
- Leitura rápida (hierarquia visual), ícones com tooltip/rótulo, foco/teclado em cards-ação.
- Não inventar métricas; refletir estado real.

## References
- Mock (aba Início), `02`, `03`, `04` §3, `06` F2, `07`, `08`.
