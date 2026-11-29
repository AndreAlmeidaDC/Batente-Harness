---
schema_version: 1
id: BUG-20261129-FK5T
display_number: 1
title: Namespace de memória colide entre departamentos do mesmo tenant
status: active
phase: delivering
severity: critical
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: seguranca-governanca
module: memoria
feature: isolamento-tenant
labels: [isolamento, vazamento-de-dados]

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
    - _reversa_sdd/memoria_agentica/design.md
    - _reversa_sdd/memoria_agentica/requirements.md#rf-03
  affected_code:
    - memoria_agentica/services/fachada.py
  root_cause:
    state: confirmed
    hypothesis: O namespace do EpochDB era montado como nível:agente:usuario e ignorava o department_id, então todos os departamentos de um mesmo tenant compartilhavam o mesmo espaço de memória.
    causal_path:
      - MemoriaService.__init__ monta namespace com agente_id e usuario_id
      - department_id nunca entra no namespace
      - escopo department cai em "department::" para todo o tenant
    evidence:
      - ref: memoria_agentica/services/fachada.py
        observation: namespace usava self.escopo.agente_id or "" sem department_id
      - ref: memoria_agentica/tests/test_isolamento.py
        observation: teste novo prova que dois departamentos do mesmo tenant geram namespaces distintos
    code_refs:
      - file: memoria_agentica/services/fachada.py
        symbol: namespace_do_escopo
        commit: a615e68
  reproduction_tests:
    - memoria_agentica/tests/test_isolamento.py::TestNamespaceEscopo::test_departamentos_distintos_nao_compartilham_namespace
  regression_tests:
    - memoria_agentica/tests/test_isolamento.py::TestNamespaceEscopo::test_departamentos_distintos_nao_compartilham_namespace
    - memoria_agentica/tests/test_isolamento.py::TestNamespaceEscopo::test_escopo_de_agente_preserva_namespace_existente

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: memoria_agentica/services/fachada.py
    purpose: Inclui department_id no slot central do namespace e extrai namespace_do_escopo.
  - id: CHG-002
    kind: test
    artifact: memoria_agentica/tests/test_isolamento.py
    purpose: Prova que departamentos distintos não compartilham namespace.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Namespace de memória colide entre departamentos do mesmo tenant

## Summary

A fachada de memória montava o namespace do EpochDB apenas com nível, agente e
usuário. O `department_id` ficava de fora, então todo escopo de departamento de
um mesmo tenant produzia `department::` e compartilhava memória com os demais
departamentos.

## Expected Behavior

O isolamento é por tenant, departamento, agente e usuário
(`_reversa_sdd/memoria_agentica/requirements.md#rf-03`). Departamentos
diferentes do mesmo tenant não podem ler a memória um do outro.

## Actual Behavior

`namespace_do_escopo` (antes inline no `__init__`) gerava o mesmo namespace para
`dept_a` e `dept_b` do mesmo tenant.

## Steps to Reproduce

1. Resolver escopo com `tenant_id=t1, department_id=dept_a` e com `dept_b`.
2. Comparar o namespace gerado.
3. Antes da correção os dois eram `department::`.

## Evidence

- `memoria_agentica/services/fachada.py` — `namespace_do_escopo`.
- `memoria_agentica/tests/test_isolamento.py` — `TestNamespaceEscopo`.

## Suspected Area

`memoria_agentica/services/fachada.py`, construção do namespace do `EpochAdapter`.

## Acceptance Criteria

- [x] Dois departamentos do mesmo tenant geram namespaces diferentes.
- [x] O namespace de agente preserva o formato anterior (`agente:<id>:<usuario>`).
- [x] Teste de regressão cobre os dois casos.

## Traceability

Specs: `_reversa_sdd/memoria_agentica/design.md`,
`_reversa_sdd/memoria_agentica/requirements.md#rf-03`.
Código afetado: `memoria_agentica/services/fachada.py`.

## Resolution

Causa raiz confirmada: o `department_id` não entrava no namespace. A função
`namespace_do_escopo` passou a usar `agente_id or department_id` no slot central.
Teste de regressão verde.

`closure.satisfied: false` porque a política do registro é `production-service`:
falta entrega e janela de observação em produção.

## Agent Notes

A correção altera o namespace de departamentos já existentes. Dados gravados
antes da correção ficam no namespace antigo (`department::`); se houver memória
de produção nesse formato, planejar migração/expiração antes do deploy.
