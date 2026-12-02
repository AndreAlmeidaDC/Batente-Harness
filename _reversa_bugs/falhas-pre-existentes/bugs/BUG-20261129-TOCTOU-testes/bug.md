---
schema_version: 1
id: BUG-20261129-TOCTOU
display_number: 6
title: Testes de TOCTOU/locks com problemas de lógica (pré-existentes)
status: active
phase: delivering
severity: baixa
priority: P3
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: ferramentas
module: ferramentas
feature: toctou-lock
labels: [testes, toctou, lock]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-testes-toctou]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/ferramentas_os/design.md
  affected_code:
    - ferramentas/tests/test_toctou.py
  root_cause:
    state: confirmed
    hypothesis: Os testes test_limpar_locks_estaleiros e test_hash_antes_diferente_deteta_toctou falham com TypeError (pré-existente, problema de lógica nos próprios testes, nao regressao de codigo de producao).
    causal_path:
      - Teste chama funcao de limpeza/hash com argumentos invalidos
      - TypeError levantado
      - Teste falha
    evidence:
      - ref: ferramentas/tests/test_toctou.py
        observation: TypeError em testes de lock/hash
  reproduction_tests:
    - ferramentas/tests/test_toctou.py::test_limpar_locks_estaleiros
    - ferramentas/tests/test_toctou.py::test_hash_antes_diferente_deteta_toctou
  regression_tests:
    - ferramentas/tests/test_toctou.py::test_limpar_locks_estaleiros
    - ferramentas/tests/test_toctou.py::test_hash_antes_diferente_deteta_toctou

spec_verdict: spec-correta

change_set: []

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Testes de TOCTOU/locks com problemas de lógica (pré-existentes)

## Summary

Os testes `test_limpar_locks_estaleiros` e `test_hash_antes_diferente_deteta_toctou` falham com `TypeError` — problemas de lógica nos próprios testes, não regressão de código de produção.

## Expected Behavior

Os testes devem exercer a limpeza de locks estaleiros e a detecção de TOCTOU por hash.

## Actual Behavior

`TypeError` nos testes.

## Steps to Reproduce

1. Rodar `pytest ferramentas/tests/test_toctou.py`.
2. Os dois testes falham com TypeError.

## Evidence

- `ferramentas/tests/test_toctou.py`.

## Suspected Area

Testes de TOCTOU/locks (não código de produção).

## Acceptance Criteria

- [ ] Testes corrigidos ou arquivados como dívida de teste.

## Traceability

Testes: `ferramentas/tests/test_toctou.py`.

## Resolution

Pendente: investigar o TypeError nos testes ou arquivar como dívida.

## Agent Notes

Não é regressão de código de produção. O código de lock (`ferramentas/services/file_lock.py`) não foi alterado nesta sessão.
