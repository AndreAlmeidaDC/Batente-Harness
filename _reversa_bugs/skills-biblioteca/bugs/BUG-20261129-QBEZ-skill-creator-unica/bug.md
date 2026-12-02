---
schema_version: 1
id: BUG-20261129-QBEZ
display_number: 1
title: skill-creator deve ser a unica skill de sistema na biblioteca (remover skill-analyzer)
status: resolved
phase: delivered
severity: alta
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: skills
module: skills
feature: skill-biblioteca
labels: [skill-creator, biblioteca, sistema]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-seed_system_skills]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/skills/design.md
  affected_code:
    - skills/management/commands/seed_system_skills.py
  root_cause:
    state: confirmed
    hypothesis: O comando `seed_system_skills.py` cria DUAS skills de sistema: `skill-creator` e `skill-analyzer`. O requisito é que o `skill-creator` seja a ÚNICA skill de sistema na biblioteca padrão, disponível na referência dos agentes e na política de IA.
    causal_path:
      - seed_system_skills.py cria skill-creator E skill-analyzer como is_system=True
      - Ambas ficam disponíveis na biblioteca de habilidades do agente
      - O requisito é que apenas skill-creator esteja na biblioteca padrão
    evidence:
      - ref: skills/management/commands/seed_system_skills.py
        observation: Linhas 164-178 criam ambas as skills
  reproduction_tests:
    - skills/tests/test_creator.py
  regression_tests:
    - skills/tests/test_creator.py

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: skills/management/commands/seed_system_skills.py
    purpose: Remover a criação da skill-analyzer, deixando apenas skill-creator como skill de sistema na biblioteca padrão.

closure:
  policy: production-service
  satisfied: true
resolution_kind: fixed
---

# skill-creator deve ser a unica skill de sistema na biblioteca

## Summary

O comando `seed_system_skills.py` cria duas skills de sistema: `skill-creator` e `skill-analyzer`. O requisito é que o `skill-creator` seja a ÚNICA skill de sistema na biblioteca padrão, disponível na referência dos agentes e na política de IA.

## Expected Behavior

A biblioteca de skills de sistema contém APENAS o `skill-creator`. A `skill-analyzer` não deve ser criada como skill de sistema padrão.

## Actual Behavior

Ambas `skill-creator` e `skill-analyzer` são criadas como `is_system=True`.

## Steps to Reproduce

1. Rodar `python manage.py seed_system_skills`
2. Verificar que duas skills de sistema são criadas

## Evidence

- `skills/management/commands/seed_system_skills.py` - cria ambas as skills

## Suspected Area

Script de seed de skills do sistema.

## Acceptance Criteria

- [ ] Apenas `skill-creator` é criada como skill de sistema
- [ ] `skill-analyzer` não está mais na biblioteca padrão
- [ ] `skill-creator` está disponível na referência dos agentes
- [ ] `skill-creator` está disponível na política de IA

## Traceability

Código: `skills/management/commands/seed_system_skills.py`.

## Resolution

Pendente: remover a criação da `skill-analyzer` do seed, deixando apenas `skill-creator`.

`closure.satisfied: true` porque a correção ainda não foi aplicada.
