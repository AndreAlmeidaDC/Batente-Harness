# Surface: Inbox & Aprovações

- **ID:** S5
- **Mode:** Operate
- **Phase:** F2
- **Status:** redesign de fila e decisão

## Purpose
Centralizar decisões humanas pendentes (aprovações/gates) com contexto suficiente para aprovar/rejeitar com segurança, e refletir impacto no estado da operação.

## Scope (rotas / templates / áreas)
- `/inbox/` (`inbox_aprovacao`), listagem e contagem/badge.
- `/inbox/<uuid:request_id>/<str:acao>/` (`decidir_aprovacao`, ação mutável).

## Key UX (alinhado a `DESIGN.md` e `03`)
- Lista priorizada por urgência/risco/tempo, com resumo do pedido, colaborador/ação, motivo e nível de risco.
- Ações claras (aprovar/rejeitar) com confirmação quando apropriado; feedback de resultado.
- Estados vazio (“nada pendente”), erro e sucesso; link para contexto (sessão/execução) quando houver.

## Backend & data (`04`, `05`, `07`)
- `views/inbox.py` e modelos de aprovação; contagem alimenta Início/Operação/shell.
- Autorização conforme capacidade/risco (`GovernanceLevel.can_approve_risk`, papéis) e escopo do tenant/departamento (`07`).
- Auditoria das decisões preservada.

## Accessibility & constraints
- Botões/ações acessíveis por teclado, foco visível, rótulos claros (não só ícone/cor).
- Decisão sempre validada no servidor; UI não antecipa permissão não concedida.

## References
- Mock (fila de atenção/inbox), `02`, `03`, `04` §5, `05`, `06` F2, `07`, `08`.
