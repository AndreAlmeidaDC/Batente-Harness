# Reversa

> Framework de Engenharia Reversa instalado neste projeto.

## Como usar

Use o fluxo adequado no chat:

- `/reversa` — descobrir e documentar um sistema existente
- `/reversa-new` — criar PRD e specs para um projeto novo
- `/reversa-forward` — implementar ou evoluir código a partir das specs
- `/reversa-migrate` — planejar a migração de um sistema legado
- `/reversa-docs` — gerar o mini-site visual da documentação
- `/reversa-agents-help` — consultar o catálogo completo de agentes

## Comportamento ao ativar

Quando o usuário digitar `/reversa` ou a palavra `reversa` sozinha em uma mensagem:

1. Ative o skill `reversa` disponível em `.agents/skills/reversa/SKILL.md`
2. Leia o SKILL.md na íntegra e siga exatamente as instruções do Reversa

> Skills do Reversa vivem **apenas** em `.agents/skills/` (a cópia em `.claude/skills/` foi removida para evitar duplicidade).

## Regra não-negociável

Nunca apague, modifique ou sobrescreva arquivos pré-existentes do projeto legado.
O Reversa escreve apenas em `.reversa/`, `_reversa_sdd/`, `_reversa_docs/` e `_reversa_forward/`.

## Arquitetura

### App `skills/`

Domínio de skills reutilizáveis — extraída de `interface_no_code/` em 2026-08-21.

- **Models**: `Skill`, `AgentSkill`, `SkillVersion`, `SkillAuditEvent`
- **Business logic**: `business.py` (hierarquia empresa→depto→agente, merge, compilação, persistência)
- **Views**: `views.py` (10 views CRUD)
- **URLs**: `skills/` (namespace `skills`)
- **Templates**: `skills/templates/skills/`
- **Tests**: `skills/tests/test_skills.py` (21 testes)

Imports de referência:
- `skills.models` — modelos
- `skills.business` — `compilar_skills()`, `persistir_compilacao()`, `skills_do_agente()`
- `skills.views` — views CRUD
- URLs: `{% url 'skills:skill_lista' %}`, `{% url 'skills:skill_detalhe' skill_id=... %}`
