---
schema_version: 1
id: BUG-20261129-NLPK
display_number: 5
title: Template chat nao contem DOMPurify/marked esperado pelo teste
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
feature: chat-sanitizacao
labels: [template, dompurify, teste]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-teste-sanitize-chat]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/interface_no_code/design.md
  affected_code:
    - interface_no_code/tests/test_sanitize_chat.py
  root_cause:
    state: confirmed
    hypothesis: O teste espera a string exata "el.innerHTML = DOMPurify.sanitize(marked.parse(cleaned.trim()))" no template, mas o template foi refatorado para tratar marked.parse de forma assíncrona (parsed.then) com DOMPurify.sanitize(typeof html === 'string' ? html : String(html)). O teste esta desatualizado.
    causal_path:
      - Template chat_agente.html refatorado para marked.parse assíncrono
      - Teste espera string antiga
      - assertContains falha
    evidence:
      - ref: interface_no_code/tests/test_sanitize_chat.py:43
        observation: string antiga nao encontrada no template
  reproduction_tests:
    - interface_no_code/tests/test_sanitize_chat.py::SanitizacaoChatTests::test_dom_purify_carregado_e_exigido_no_render
    - interface_no_code/tests/test_sanitize_chat.py::SanitizacaoChatTests::test_renderer_de_code_escapa_html_bruto
  regression_tests:
    - interface_no_code/tests/test_sanitize_chat.py::SanitizacaoChatTests::test_dom_purify_carregado_e_exigido_no_render

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: interface_no_code/tests/test_sanitize_chat.py
    purpose: Atualizar teste para corresponder ao novo trecho DOMPurify.sanitize do template.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Template chat nao contem DOMPurify/marked esperado pelo teste

## Summary

O teste `test_dom_purify_carregado_e_exigido_no_render` espera a string exata
`el.innerHTML = DOMPurify.sanitize(marked.parse(cleaned.trim()))` no template,
mas o template foi refatorado para tratar `marked.parse` de forma assíncrona
(`parsed.then`) com `DOMPurify.sanitize(typeof html === 'string' ? html : String(html))`.
O teste está desatualizado.

## Expected Behavior

O teste deve verificar que `DOMPurify.sanitize` é usado antes de `innerHTML`.

## Actual Behavior

`AssertionError: False is not true : Couldn't find 'el.innerHTML = DOMPurify.sanitize(marked.parse(cleaned.trim()))'`.

## Steps to Reproduce

1. Rodar `pytest interface_no_code/tests/test_sanitize_chat.py`.
2. O teste falha na assertContains da string antiga.

## Evidence

- `interface_no_code/tests/test_sanitize_chat.py` linha 43.

## Suspected Area

Teste de sanitização de chat desatualizado.

## Acceptance Criteria

- [ ] Teste usa a string correta do template atual.
- [ ] Teste verde.

## Traceability

Teste: `interface_no_code/tests/test_sanitize_chat.py`.

## Resolution

Corrigido: teste atualizado para a nova string do template.
