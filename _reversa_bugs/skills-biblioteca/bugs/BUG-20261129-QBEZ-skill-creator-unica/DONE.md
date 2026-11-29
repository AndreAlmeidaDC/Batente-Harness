Este bug está encerrado. Nenhum agente deve modificar esta pasta.
Reabertura: remova este arquivo conscientemente, ou registre um bug novo com regression-of.

Data: 2026-11-29
resolution_kind: fixed

O que foi feito:
- skills/management/commands/seed_system_skills.py: removida a criação da skill-analyzer. Apenas skill-creator é criada como skill de sistema na biblioteca padrão.

Verificacao:
- skills/tests/test_uso_skill_agente.py::test_skill_creator_e_unica_skill_sistema: chama seed_system_skills e verifica que apenas skill-creator existe (is_system=True), skill-analyzer nao existe, e ha exatamente 1 skill de sistema. TESTE VERDE.
