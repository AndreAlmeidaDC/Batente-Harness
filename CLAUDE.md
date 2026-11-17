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


## Política de edição do legado (Reversa)

Antes de criar, modificar ou apagar qualquer arquivo fora das pastas próprias do Reversa, leia `.reversa/reversa-config.json` e obedeça ao resultado:

- Arquivo ausente, JSON inválido ou campo com tipo errado: trate como `allowLegacyEdits: false` (falha segura, nenhuma escrita fora das pastas do Reversa).
- `allowLegacyEdits: false`: recuse a escrita, informando o caminho recusado, o estado atual da config e o que o usuário deve editar para liberar.
- `allowLegacyEdits: true` com `allowedPaths` não vazio: escreva apenas em caminhos que casem com algum glob da lista (globs relativos à raiz do projeto, com `/`, suportando `*` e `**`).
- `allowLegacyEdits: true` com `allowedPaths` vazio ou ausente: projeto liberado; avise uma vez por sessão que a liberação é irrestrita.

Nunca crie nem edite `.reversa/reversa-config.json` por iniciativa própria: pedido na conversa não é liberação implícita, alterações nesse arquivo são ato exclusivo do usuário.
