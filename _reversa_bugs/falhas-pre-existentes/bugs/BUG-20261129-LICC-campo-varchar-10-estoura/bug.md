---
schema_version: 1
id: BUG-20261129-LICC
display_number: 1
title: Campo varchar(10) estoura com valor muito longo (DataError) ao desinstalar MCP
status: active
phase: delivering
severity: alta
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: integracao
module: mcp_hub
feature: mcp-catalogo
labels: [dataerror, varchar, mcp]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [desinstalar-mcp-com-valor-longo]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/mcp_hub/design.md
  affected_code:
    - mcp_hub/models.py
  root_cause:
    state: confirmed
    hypothesis: Um modelo de MCP tem um campo CharField com max_length=10, e um valor mais longo que 10 caracteres está sendo gravado ao desinstalar/configurar.
    causal_path:
      - Teste chama desinstalar MCP
      - Código grava valor com mais de 10 chars em campo CharField(max_length=10)
      - Postgres levanta DataError: value too long for type character varying(10)
    evidence:
      - ref: mcp_hub/tests/test_e2e_mcp_fluxo.py::test_desinstalar_sem_erro
        observation: DataError ao desinstalar MCP
  reproduction_tests:
    - mcp_hub/tests/test_e2e_mcp_fluxo.py::TestFluxoAtivarDesativarConfigurar::test_desinstalar_sem_erro
  regression_tests:
    - mcp_hub/tests/test_e2e_mcp_fluxo.py::TestFluxoAtivarDesativarConfigurar::test_desinstalar_sem_erro

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: mcp_hub/models.py
    purpose: Aumentar max_length do campo que estoura (ou validar/truncar antes de gravar).

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Campo varchar(10) estoura com valor muito longo (DataError) ao desinstalar MCP

## Summary

Ao desinstalar um MCP, o código grava um valor com mais de 10 caracteres em um campo `CharField(max_length=10)`, causando `DataError: value too long for type character varying(10)`.

## Expected Behavior

A desinstalação do MCP deve completar sem erro de banco.

## Actual Behavior

`django.db.utils.DataError: value too long for type character varying(10)`.

## Steps to Reproduce

1. Rodar `pytest mcp_hub/tests/test_e2e_mcp_fluxo.py::TestFluxoAtivarDesativarConfigurar::test_desinstalar_sem_erro`.
2. O teste falha com DataError.

## Evidence

- `mcp_hub/tests/test_e2e_mcp_fluxo.py` — `test_desinstalar_sem_erro`.

## Suspected Area

Modelo MCP com campo muito curto.

## Acceptance Criteria

- [ ] Campo tem max_length suficiente ou validação/truncamento antes de gravar.
- [ ] Teste verde.

## Traceability

Código: `mcp_hub/models.py`.

## Resolution

Pendente: inspecionar modelo MCP para encontrar o campo varchar(10) e corrigir.

`closure.satisfied: false` porque a correção de código ainda não foi aplicada.
