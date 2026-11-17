# Surface: Organograma & Colaboradores

- **ID:** S7
- **Mode:** Operate
- **Phase:** F3 (depende de S1/S2 e catálogos)
- **Status:** unificação e redesign do fluxo principal de construção da equipe

## Purpose
Tornar o **organograma a fonte da verdade** da equipe de colaboradores digitais e unificar criação/gestão em um fluxo coerente: “contratar” colaborador como **perfil/currículo** (identidade, objetivos, competências, ferramentas, conduta, modelo), com **Kit de Governança + Política de IA aplicados automaticamente** e opções filtradas pela política.

## Scope (rotas / templates / áreas)
- **Organograma/equipe:** `/equipe/` (`equipe_organograma`), `/equipe/contratar/`, `/equipe/status/` (AJAX), `/equipe/mover/`.
- **Designer/colaborador (unificar como perfil avançado/detalhe):** `/designer/`, `/designer/novo/`, `/designer/criar/`, `/designer/<id>/editar/`, `/designer/<id>/compilar/`, `/designer/<id>/<acao>/` (status/ciclo de vida), `/designer/<id>/chat-teste/`, `/designer/<id>/chat-teste-logs/`, `/designer/<id>/auditoria/`.
- **Tarefas do colaborador (detalhe, integrado à agenda):** `/designer/<id>/agendamentos/`, novo/status/executar, `/designer/<id>/execucoes/<id>/`.

## Key UX (alinhado a `DESIGN.md` e `03`)
- Árvore Empresa → áreas → colaboradores e vagas; status e execução ao vivo (`equipe_status_execucao`); criar área e contratar no contexto; mover entre áreas.
- **Perfil/currículo** em seções-ícone (Identificação, Objetivos, Competências/conhecimento, Ferramentas/integrações, Conduta/limites, Capacidade/modelo) + modo avançado recolhido.
- Bloco fixo visível: “Kit de Governança + Política de IA inclusos automaticamente ao criar” (sucesso/compliance) com explicação.
- Detalhe do colaborador: ciclo de vida, tarefas/agenda, chat-teste, auditoria/execuções, edição — ações contextuais sem poluir telas principais.
- Desambiguar e convergir Designer/Contratar (rotas legadas redirecionam ou viram avançado).

## Backend & data (`04`, `05`, `07`)
- `interface_no_code/views_equipe.py`, `services/equipe_kit.py` (`aplicar_kit_harness`); `agent_designer/views.py`, `views_agendamento.py`, `views_auditoria.py`, `views_chat_teste.py`; modelo `AgentTemplate` (life_status, prontidão, ativar/pausar/desativar).
- Catálogos: MCP (`ferramentas_mcp`), REST (`RestToolConfig`), skills (`scoped_skills`), LLM (`TenantModelConfig`), RAG — **filtrar por política ativa no backend e refletir na UI**.
- Permissões/escopo: `requerir_supervisor`, `scoped_templates`, `pode_criar_agentes`, `pode_gerenciar_departamentos`, escopo matriz+filiais/depto (`07`).
- Validações inline; submissão rejeitada se opção/política inválida (fail-closed).

## Accessibility & constraints
- Árvore/organograma navegável por teclado e com alternativas de lista/foco; nós com tooltip+rótulo.
- Não permitir criação sem kit/política aplicada; não expor capacidades não autorizadas.

## References
- Mock (aba Organograma + modal/perfil colaborador), `02`, `03`, `04` §6, `05`, `06` F3, `07`, `08`.
