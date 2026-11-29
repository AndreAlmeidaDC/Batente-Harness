---
schema_version: 1
id: BUG-20261129-YYSM
display_number: 8
title: Template de erro exibe mensagem diferente do esperado pelo teste
status: active
phase: delivering
severity: baixa
priority: P3
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: front-end
module: interface_no_code
feature: chat-erro-template
labels: [template, erro, teste]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-teste-erro-no-template]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/interface_no_code/design.md
  affected_code:
    - interface_no_code/tests/test_erro_no_template.py
  root_cause:
    state: confirmed
    hypothesis: O teste espera a string "Detalhes nao disponiveis" no template de erro de sessao, mas o template exibe "Falha sem motivo detalhado registrado. Abra o relatorio para ver a trilha e os logs.". O teste esta desatualizado apos refatoracao do template de erro.
    causal_path:
      - Template de erro refatorado com mensagem diferente
      - Teste espera string antiga
      - assertContains falha
    evidence:
      - ref: interface_no_code/tests/test_erro_no_template.py:69
        observation: string "Detalhes nao disponiveis" nao encontrada
  reproduction_tests:
    - interface_no_code/tests/test_erro_no_template.py::ErroRealNoTemplateTests::test_sem_causa_mostra_fallback
  regression_tests:
    - interface_no_code/tests/test_erro_no_template.py::ErroRealNoTemplateTests::test_sem_causa_mostra_fallback

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: interface_no_code/tests/test_erro_no_template.py
    purpose: Atualizar teste para corresponder à mensagem atual do template de erro.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Template de erro exibe mensagem diferente do esperado pelo teste

## Summary

O teste `test_sem_causa_mostra_fallback` espera a string "Detalhes nao disponiveis"
no template de erro de sessão, mas o template exibe "Falha sem motivo detalhado
registrado. Abra o relatório para ver a trilha e os logs.". O teste está
desatualizado após refatoração do template de erro.

## Expected Behavior

O teste deve verificar a mensagem atual do template.

## Actual Behavior

`AssertionError: False is not true : Couldn't find 'Detalhes nao disponiveis'`.

## Steps to Reproduce

1. Rodar `pytest interface_no_code/tests/test_erro_no_template.py::test_sem_causa_mostra_fallback`.
2. O teste falha na assertContains.

## Evidence

- `interface_no_code/tests/test_erro_no_template.py` linha 69.

## Suspected Area

Teste de template de erro desatualizado.

## Acceptance Criteria

- [ ] Teste usa a mensagem atual do template.
- [ ] Teste verde.

## Traceability

Teste: `interface_no_code/tests/test_erro_no_template.py`.

## Resolution

Pendente: atualizar o teste para a mensagem atual do template.
