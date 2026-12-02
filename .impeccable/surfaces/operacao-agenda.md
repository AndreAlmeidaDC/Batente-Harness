# Surface: Operação & Agenda de tarefas

- **ID:** S6
- **Mode:** Operate
- **Phase:** F2 (com dependências de S7/dados e contrato de agenda em `04`)
- **Status:** nova visão consolidada + evolução de `/painel/tarefas/`

## Purpose
Oferecer um centro operacional da Empresa: saúde/KPIs, fila de atenção e **agenda de tarefas dos colaboradores** em visão **macro mensal (calendário)** e **operacional** (hoje/próximas/recentes, lista), com ações rápidas e drill-down para execução/trace/sessão.

## Scope (rotas / templates / áreas)
- Visão consolidada de Operação (rota/view a definir/adaptar conforme `04` §5, `06` F2).
- `/painel/tarefas/` (`dashboard_tarefas`) como base de dashboard de tarefas por departamento/calendário — evoluir para agenda consolidada.
- Consumo/atalhos para ações existentes: `/designer/<id>/agendamentos/`, `agendamento_novo`, `agendamento_status`, `agendamento_executar`, `/designer/<id>/execucoes/<execucao_id>/`.
- Drill-downs relacionados: `/sessao/<id>/`, `/auditoria/sessao/<id>/*`, painéis (`/painel/*`).

## Key UX (alinhado a `DESIGN.md` e `03`)
- **Calendário mensal macro:** grade 7 colunas, marcadores (dots) por status/tipo, “hoje” destacado, tooltip por dia com tarefas/horários/estado; navegação de mês.
- **Lista operacional:** hoje/próximas e recentes, ícones por tipo (CRON/e-mail/webhook/manual), estado (prevista, em execução, concluída, falha, pausada, gatilho), ações ícone (executar, pausar/ativar, acompanhar, detalhe).
- Filtros (colaborador/área, tipo, estado) e KPIs (ativas, próximas hoje, em execução, falhas 24h).
- Falhas e pendências visíveis com caminho de correção/retry/detalhe.

## Backend & data (`04`, `05`, `07`)
- `Agendamento` e `AgendamentoExecucao` (`agente_runtime/models.py`), lógica em `agente_runtime/agendamento.py` (`agendamento_casa`, `calcular_proxima_execucao`, etc.).
- **Criar:** endpoint/view agregada por tenant/mês: ocorrências previstas de CRON no intervalo + execuções reais; escopo `agent_template__department__tenant=request.tenant` (e escopo do usuário). Contrato proposto em `04` §5.
- Ações de executar/pausar respeitam permissão (`pode_executar_rotinas`, escopo) e validação server-side.
- Webhooks/gatilhos externos preservados (sem UI); execuções vinculam sessão/trace.

## Accessibility & constraints
- Células do calendário e ações acessíveis por teclado/foco; tooltip não é único canal (detalhe/lista disponível).
- Responsivo: fallback de lista/visão operacional em telas menores.
- Performance: agregar por mês, limitar expansão, paginação no detalhe.

## References
- Mock (aba Operação + agenda mensal), `02`, `03` (Agenda), `04` §5, `05` (agendamentos/Celery), `06` F2, `07`, `08`.
