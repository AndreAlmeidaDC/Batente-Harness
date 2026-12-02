---
schema_version: 1
id: BUG-20261129-UXMH
display_number: 7
title: Confiança malformada derruba toda a injeção de memória
status: active
phase: delivering
severity: medium
priority: P2
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: agentes
module: memoria
feature: chat-profissional
labels: [robustez, memoria]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "2/2"
  suspected_triggers: [metadado-confianca-nao-numerico]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/memoria_agentica/design.md
  affected_code:
    - memoria_agentica/services/fachada.py
  root_cause:
    state: confirmed
    hypothesis: O código convertia metadata["confianca"] com float() sem tratar TypeError/ValueError; um único item malformado levantava exceção e o chamador descartava o contexto inteiro.
    causal_path:
      - item de memória traz metadata["confianca"] = "alta"
      - float("alta") levanta ValueError
      - injetar_contexto propaga a exceção
      - react_loop_helpers captura e descarta toda a memória do turno
    evidence:
      - ref: memoria_agentica/services/fachada.py
        observation: float() sem try nas duas rotas (injeção e recuperação)
      - ref: agente_runtime/grafo/react_loop_helpers.py
        observation: except Exception descarta a injeção inteira
    code_refs:
      - file: memoria_agentica/services/fachada.py
        symbol: MemoriaService.injetar_contexto
        commit: a615e68
  reproduction_tests:
    - memoria_agentica/tests/test_injecao_robustez.py::test_confianca_malformada_nao_derruba_injecao
  regression_tests:
    - memoria_agentica/tests/test_injecao_robustez.py::test_confianca_malformada_nao_derruba_injecao

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: memoria_agentica/services/fachada.py
    purpose: Coage confiança com try/except e usa 0.5 quando o metadado é inválido.
  - id: CHG-002
    kind: test
    artifact: memoria_agentica/tests/test_injecao_robustez.py
    purpose: Prova que um item malformado não impede a injeção dos demais.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Confiança malformada derruba toda a injeção de memória

## Summary

`injetar_contexto` (e `recuperar_memorias`) convertia
`metadata["confianca"]` com `float()` sem proteção. Um item com valor não
numérico levantava `ValueError`; o chamador em `react_loop_helpers` capturava a
exceção e descartava **toda** a memória do turno.

## Expected Behavior

Um item com metadado inválido é tratado com a confiança padrão (0.5) e os
demais itens continuam sendo injetados.

## Actual Behavior

A exceção subia e o turno ficava sem nenhuma memória.

## Steps to Reproduce

1. Gravar (ou mockar) uma memória com `metadata={"confianca": "alta"}`.
2. Chamar `MemoriaService.injetar_contexto()`.
3. Antes da correção: `ValueError`; o contexto inteiro era perdido.

## Evidence

- `memoria_agentica/services/fachada.py`.
- `memoria_agentica/tests/test_injecao_robustez.py`.

## Suspected Area

Fachada de memória, leitura de metadados.

## Acceptance Criteria

- [x] Confiança não numérica vira 0.5.
- [x] Itens válidos continuam injetados.
- [x] As duas rotas (injeção e recuperação) tratam o erro.
- [x] Teste de regressão verde.

## Traceability

Código: `memoria_agentica/services/fachada.py`.
Chamador: `agente_runtime/grafo/react_loop_helpers.py`.

## Resolution

`float()` passou a ser envolvido por `try/except (TypeError, ValueError)` nas
duas rotas, com fallback 0.5. Nenhuma mudança para metadados válidos.

## Agent Notes

A causa raiz é a ausência de validação na escrita (`armazenar_nota` aceita
`metadados` arbitrários). Endurecer o schema na gravação fica como dívida
separada.
