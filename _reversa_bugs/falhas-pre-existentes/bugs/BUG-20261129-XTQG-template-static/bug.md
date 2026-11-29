---
schema_version: 1
id: BUG-20261129-XTQG
display_number: 2
title: Template nao carrega tag static (KeyError static)
status: active
phase: delivering
severity: alta
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: front-end
module: interface_no_code
feature: templates
labels: [template, static, tag]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [acessar-registro]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/interface_no_code/design.md
  affected_code:
    - interface_no_code/templates/* (template com {% static %} sem {% load static %})
  root_cause:
    state: confirmed
    hypothesis: Um template usa a tag {% static %} sem carregar a biblioteca static com {% load static %}, causando KeyError: 'static' ao renderizar.
    causal_path:
      - View renderiza template com {% static %}
      - Template nao tem {% load static %}
      - Django levanta KeyError: 'static'
    evidence:
      - ref: interface_no_code/tests/test_auth_rate_limit.py
        observation: KeyError: 'static' ao acessar /registro/
  reproduction_tests:
    - interface_no_code/tests/test_auth_rate_limit.py::test_registro_bloqueado_apos_tentativas
  regression_tests:
    - interface_no_code/tests/test_auth_rate_limit.py::test_registro_bloqueado_apos_tentativas

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: interface_no_code/templates/*
    purpose: Adicionar {% load static %} no template que usa {% static %}.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Template nao carrega tag static (KeyError static)

## Summary

Um template usa `{% static %}` sem `{% load static %}`, causando `KeyError: 'static'` ao renderizar a página de registro.

## Expected Behavior

O template deve carregar a biblioteca static antes de usar a tag.

## Actual Behavior

`KeyError: 'static'` e `TemplateSyntaxError: Invalid block tag on line 8: 'static'`.

## Steps to Reproduce

1. Acessar a view de registro que renderiza o template afetado.
2. O servidor retorna 500 com TemplateSyntaxError.

## Evidence

- `interface_no_code/tests/test_auth_rate_limit.py::test_registro_bloqueado_apos_tentativas`.

## Suspected Area

Template de registro/erro em `interface_no_code/templates/`.

## Acceptance Criteria

- [ ] Template tem `{% load static %}` antes de usar `{% static %}`.
- [ ] Teste verde.

## Traceability

Código: templates em `interface_no_code/templates/`.

## Resolution

Pendente: encontrar o template afetado e adicionar `{% load static %}`.

`closure.satisfied: false` porque a correcao ainda nao foi aplicada.
