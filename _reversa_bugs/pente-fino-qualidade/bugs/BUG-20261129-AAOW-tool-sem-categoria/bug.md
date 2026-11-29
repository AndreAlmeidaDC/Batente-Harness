---
schema_version: 1
id: BUG-20261129-AAOW
display_number: 3
title: verificar_tool libera tool sem categoria declarada
status: active
phase: delivering
severity: high
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: seguranca-governanca
module: agente_runtime
feature: catalogo-tools-allowlist
labels: [fail-closed, politica-de-ia]

visibility: normal
security_suspected: true

reproduction:
  classification: deterministic
  rate: "3/3"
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
    hypothesis: A função só comparava a categoria quando ela era truthy; categoria None caía no return True final.
    causal_path:
      - verificar_tool recebe categoria=None
      - a checagem `if categoria and categoria not in categorias` é pulada
      - o fluxo chega ao `return True, ""`
    evidence:
      - ref: agente_runtime/grafo/politica_guardrails.py
        observation: ramo final liberava sem categoria
    code_refs:
      - file: agente_runtime/grafo/politica_guardrails.py
        symbol: verificar_tool
        commit: a615e68
  reproduction_tests:
    - agente_runtime/tests/test_politica_guardrails.py::test_tool_sem_categoria_fail_closed
  regression_tests:
    - agente_runtime/tests/test_politica_guardrails.py::test_tool_sem_categoria_fail_closed
    - agente_runtime/tests/test_politica_guardrails.py::test_tool_nao_nativa_sem_categoria_com_apenas_nativas_permitidas_bloqueada
    - agente_runtime/tests/test_politica_guardrails.py::test_tool_nativa_permitida_sem_categoria_passa

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: agente_runtime/grafo/politica_guardrails.py
    purpose: Bloqueia tool sem categoria (fail-closed) antes da comparação.
  - id: CHG-002
    kind: test
    artifact: agente_runtime/tests/test_politica_guardrails.py
    purpose: Cobre categoria None, lista só de nativas e nativa explicitamente permitida.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# verificar_tool libera tool sem categoria declarada

## Summary

`verificar_tool` era fail-open para tools sem categoria: se a política tinha
categorias permitidas e a tool chegava com `categoria=None`, a comparação era
pulada e a função retornava `True`.

## Expected Behavior

Toda tool precisa provar que pertence a uma categoria autorizada. Sem categoria
declarada, o resultado é bloqueado (fail-closed), conforme
`docs/politica-ia-canvas-e-enforcement.md`.

## Actual Behavior

`verificar_tool(estado, "tool_x", categoria=None)` retornava `(True, "")` com
`categorias_tools_permitidas=["leitura"]`.

## Steps to Reproduce

1. Montar estado com `categorias_tools_permitidas=["leitura"]`.
2. Chamar `verificar_tool(estado, "tool_sem_categoria", categoria=None)`.
3. Antes da correção: `ok=True`.

## Evidence

- `agente_runtime/grafo/politica_guardrails.py`.
- `agente_runtime/tests/test_politica_guardrails.py`.

## Suspected Area

Guardrail de tools da Política de IA.

## Acceptance Criteria

- [x] Categoria ausente bloqueia.
- [x] Tool nativa explicitamente permitida continua liberada mesmo sem categoria.
- [x] Lista apenas de nativas não libera tool não listada.
- [x] Testes verdes.

## Traceability

Spec: `docs/politica-ia-canvas-e-enforcement.md`.
Código: `agente_runtime/grafo/politica_guardrails.py`.

## Resolution

Adicionado o ramo `if not categoria: return False, "Tool ... sem categoria
declarada (fail-closed)."` antes da comparação com as categorias. A ordem
preserva a prevalência da lista nominal de nativas permitidas.

## Agent Notes

Chamadores que passavam `categoria=None` de propósito (ex.: wrappers que não
declaram categoria) agora são bloqueados. Se algum wrapper legítimo existir,
ele precisa declarar a categoria no `ToolSpec`.
