---
schema_version: 1
id: BUG-20261129-QXNF
display_number: 4
title: verificar_plugin estoura ValueError com classificação desconhecida
status: active
phase: delivering
severity: medium
priority: P2
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: seguranca-governanca
module: agente_runtime
feature: catalogo-tools-allowlist
labels: [fail-closed, disponibilidade]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "2/2"
  suspected_triggers: []

blocking: []

relationships: []

traceability:
  specs:
    - docs/politica-ia-canvas-e-enforcement.md#2-enforcement-fail-closed-em-tempo-de-execução
  affected_code:
    - agente_runtime/grafo/politica_guardrails.py
  root_cause:
    state: confirmed
    hypothesis: ordem.index() era chamado sem validar se a classificação e o máximo pertencem à lista, e ValueError não era tratado.
    causal_path:
      - classificação vinda do manifesto não está em ["baixo","medio","alto","critico"]
      - ordem.index(classificacao) levanta ValueError
      - a exceção sobe e derruba a ativação do plugin
    evidence:
      - ref: agente_runtime/grafo/politica_guardrails.py
        observation: index() sem validação prévia
    code_refs:
      - file: agente_runtime/grafo/politica_guardrails.py
        symbol: verificar_plugin
        commit: a615e68
  reproduction_tests:
    - agente_runtime/tests/test_politica_guardrails.py::test_plugin_classificacao_desconhecida_fail_closed
  regression_tests:
    - agente_runtime/tests/test_politica_guardrails.py::test_plugin_classificacao_desconhecida_fail_closed
    - agente_runtime/tests/test_politica_guardrails.py::test_plugin_maximo_invalido_cai_para_menor_privilegio

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: agente_runtime/grafo/politica_guardrails.py
    purpose: Valida classificação/máximo antes do index(); desconhecida bloqueia, máximo inválido cai para baixo.
  - id: CHG-002
    kind: test
    artifact: agente_runtime/tests/test_politica_guardrails.py
    purpose: Cobre classificação desconhecida e máximo inválido.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# verificar_plugin estoura ValueError com classificação desconhecida

## Summary

`verificar_plugin` usava `ordem.index(classificacao_seguranca)` e
`ordem.index(maxima)` sem validar os valores. Um manifesto com classificação
fora da lista (ou uma política com máximo inválido) levantava `ValueError` em
vez de bloquear.

## Expected Behavior

Valor desconhecido é bloqueado (fail-closed); política com máximo inválido cai
para o menor privilégio (`baixo`), sem exceção.

## Actual Behavior

`verificar_plugin(estado, "desconhecida", [], True)` levantava `ValueError`.

## Steps to Reproduce

1. Estado com `plugin_habilitado=True`.
2. Chamar `verificar_plugin(estado, "desconhecida", [], tem_checksum=True)`.
3. Antes da correção: `ValueError: 'desconhecida' is not in list`.

## Evidence

- `agente_runtime/grafo/politica_guardrails.py`.
- `agente_runtime/tests/test_politica_guardrails.py`.

## Suspected Area

Guardrail de plugins da Política de IA.

## Acceptance Criteria

- [x] Classificação desconhecida bloqueia com motivo explícito.
- [x] Máximo inválido cai para `baixo`.
- [x] Testes verdes.

## Traceability

Spec: `docs/politica-ia-canvas-e-enforcement.md`.
Código: `agente_runtime/grafo/politica_guardrails.py`.

## Resolution

Normalização para minúsculas, validação de ambos os valores e fallback de
`maxima` para `baixo`. Nenhum caminho levanta `ValueError`.

## Agent Notes

A função `verificar_mcp` tem o mesmo padrão de categoria opcional, mas não tem
chamador em produção hoje; fica registrada como dívida separada.
