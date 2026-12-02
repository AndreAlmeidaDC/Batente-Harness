---
schema_version: 1
id: BUG-20261129-OGEV
display_number: 3
title: Seed demo cria plano open-source em vez de Plano Pro
status: active
phase: delivering
severity: baixa
priority: P3
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: onboarding
module: interface_no_code
feature: seed-demo
labels: [seed, plano, teste]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-seed-demo]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/multi_tenant/design.md
  affected_code:
    - interface_no_code/tests/test_seed_demo.py
  root_cause:
    state: confirmed
    hypothesis: O teste espera que o plano do tenant demo seja "Plano Pro", mas o seed cria um plano "open-source". O teste esta desatualizado em relacao aos dados atuais do seed.
    causal_path:
      - Teste chama seed demo
      - Seed cria plano com nome "open-source"
      - Teste afirma cfg.plan.name == "Plano Pro"
      - AssertionError
    evidence:
      - ref: interface_no_code/tests/test_seed_demo.py:65
        observation: assert cfg.plan.name == "Plano Pro" mas valor e "open-source"
  reproduction_tests:
    - interface_no_code/tests/test_seed_demo.py::test_seed_e_idempotente_e_nao_cria_segredos
  regression_tests:
    - interface_no_code/tests/test_seed_demo.py::test_seed_e_idempotente_e_nao_cria_segredos

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: interface_no_code/tests/test_seed_demo.py
    purpose: Atualizar teste para usar o nome do plano real criado pelo seed ("open-source").

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Seed demo cria plano open-source em vez de Plano Pro

## Summary

O teste `test_seed_e_idempotente_e_nao_cria_segredos` espera que o plano do tenant demo seja "Plano Pro", mas o seed cria um plano chamado "open-source". O teste está desatualizado em relação aos dados atuais do seed.

## Expected Behavior

O teste deve verificar o nome do plano real criado pelo seed.

## Actual Behavior

`AssertionError: assert 'open-source' == 'Plano Pro'`.

## Steps to Reproduce

1. Rodar `pytest interface_no_code/tests/test_seed_demo.py::test_seed_e_idempotente_e_nao_cria_segredos`.
2. O teste falha na assert do nome do plano.

## Evidence

- `interface_no_code/tests/test_seed_demo.py` linha 65.

## Suspected Area

Teste de seed demo desatualizado.

## Acceptance Criteria

- [ ] Teste usa o nome real do plano criado pelo seed.
- [ ] Teste verde.

## Traceability

Teste: `interface_no_code/tests/test_seed_demo.py`.

## Resolution

Pendente: atualizar o teste para usar "open-source" em vez de "Plano Pro".

`closure.satisfied: false` porque a correcao do teste ainda nao foi aplicada.
