---
schema_version: 1
id: BUG-20261129-E5QL
display_number: 4
title: Plano padrao nao encontrado no catalogo (teste desatualizado)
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
module: multi_tenant
feature: planos-catalogo
labels: [plano, catalogo, teste]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-teste-onboarding]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/multi_tenant/design.md
  affected_code:
    - multi_tenant/test_onboarding.py
  root_cause:
    state: confirmed
    hypothesis: O teste espera planos "Plano Starter" e "Plano Enterprise" no catalogo, mas o CATALOGO_PADRAO so tem o plano "open-source" (NOME_PLANO_PADRAO). O teste esta desatualizado apos a simplificacao do catalogo.
    causal_path:
      - Teste chama garantir_planos_padrao()
      - Catalogo so tem plano "open-source"
      - Teste acessa planos["Plano Starter"] -> KeyError
    evidence:
      - ref: multi_tenant/test_onboarding.py:65
        observation: planos["Plano Starter"] -> KeyError
      - ref: billing_byok/services/planos.py:19,51
        observation: NOME_PLANO_PADRAO="open-source", CATALOGO_PADRAO so tem um plano
  reproduction_tests:
    - multi_tenant/test_onboarding.py::test_planos_do_catalogo_tem_limites_coerentes
    - multi_tenant/test_onboarding.py::test_plano_pode_ser_informado
  regression_tests:
    - multi_tenant/test_onboarding.py::test_planos_do_catalogo_tem_limites_coerentes
    - multi_tenant/test_onboarding.py::test_plano_pode_ser_informado

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: multi_tenant/test_onboarding.py
    purpose: Atualizar testes para usar o plano real "open-source" em vez de planos inexistentes.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Plano padrao nao encontrado no catalogo (teste desatualizado)

## Summary

Os testes `test_planos_do_catalogo_tem_limites_coerentes` e `test_plano_pode_ser_informado` esperam planos "Plano Starter" e "Plano Enterprise" no catálogo, mas `CATALOGO_PADRAO` só tem o plano "open-source". Os testes estão desatualizados.

## Expected Behavior

Os testes devem usar os planos reais do catálogo.

## Actual Behavior

`KeyError: 'Plano Starter'` e `KeyError: 'Plano Enterprise'`.

## Steps to Reproduce

1. Rodar os testes do `multi_tenant/test_onboarding.py`.
2. KeyError ao acessar planos que não existem.

## Evidence

- `multi_tenant/test_onboarding.py` linhas 65 e 134.
- `billing_byok/services/planos.py` linhas 19 e 51.

## Suspected Area

Testes de onboarding desatualizados.

## Acceptance Criteria

- [ ] Testes usam o plano real "open-source".
- [ ] Testes verdes.

## Traceability

Teste: `multi_tenant/test_onboarding.py`.

## Resolution

Pendente: atualizar os testes para usar o plano "open-source".

`closure.satisfied: false` porque a correcao dos testes ainda nao foi aplicada.
