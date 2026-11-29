---
schema_version: 1
id: BUG-20261129-JZJV
display_number: 5
title: Testes de isolamento e gate de política de IA quebrados no main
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
module: memoria
feature: ci-gates
labels: [testes, ci, isolamento-testes]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "3/3"
  suspected_triggers: []

blocking: []

relationships: []

traceability:
  specs:
    - docs/standards/cicd.md
  affected_code:
    - memoria_agentica/tests/test_isolamento.py
    - memoria_agentica/tests/test_gate_politica_ia.py
  root_cause:
    state: confirmed
    hypothesis: Os testes usavam o nome antigo do campo (departamento em vez de department), criavam ConfiguracaoMemoria com dois escopos (violando a CheckConstraint) e faziam patch de um atributo de instância inexistente na classe.
    causal_path:
      - MemoriaNota/ConfiguracaoMemoria usam FK `department`
      - teste passava `departamento=` e recebia TypeError
      - ConfiguracaoMemoria exige exatamente um escopo preenchido
      - patch.object(MemoriaService, "adapter") falha porque adapter nasce no __init__
    evidence:
      - ref: memoria_agentica/tests/test_isolamento.py
        observation: TypeError em MemoriaNota.objects.create(departamento=...)
      - ref: memoria_agentica/tests/test_gate_politica_ia.py
        observation: AttributeError ao patchar atributo de instância na classe
    code_refs:
      - file: memoria_agentica/models.py
        symbol: MemoriaNota
        commit: a615e68
  reproduction_tests:
    - memoria_agentica/tests/test_isolamento.py::TestIsolamentoMultitenant
    - memoria_agentica/tests/test_gate_politica_ia.py::TestGatePoliticaIAMemoria
  regression_tests:
    - memoria_agentica/tests/test_isolamento.py::TestIsolamentoMultitenant::test_tenant_a_nao_acessa_memoria_tenant_b
    - memoria_agentica/tests/test_isolamento.py::TestIsolamentoMultitenant::test_configuracao_tenant_a_isolada
    - memoria_agentica/tests/test_gate_politica_ia.py::TestGatePoliticaIAMemoria::test_com_politica_ia_injeta_contexto

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: memoria_agentica/tests/test_isolamento.py
    purpose: Usa department e cria ConfiguracaoMemoria no nível tenant.
  - id: CHG-002
    kind: test
    artifact: memoria_agentica/tests/test_gate_politica_ia.py
    purpose: Patch da classe EpochAdapter em vez do atributo de instância.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Testes de isolamento e gate de política de IA quebrados no main

## Summary

Três testes de memória falhavam no main por desalinhamento com o modelo e por
patch no alvo errado, deixando o isolamento multi-tenant sem cobertura efetiva.

## Expected Behavior

A suíte de `memoria_agentica/tests` passa e cobre isolamento entre tenants e o
gate fail-closed de política de IA (`docs/standards/cicd.md`).

## Actual Behavior

- `MemoriaNota.objects.create(departamento=...)` → `TypeError`.
- `ConfiguracaoMemoria.objects.create(tenant=..., department=...)` →
  violação da CheckConstraint (exatamente um escopo).
- `patch.object(MemoriaService, "adapter")` → `AttributeError`.

## Steps to Reproduce

1. Rodar `pytest memoria_agentica/tests/test_isolamento.py`.
2. Rodar `pytest memoria_agentica/tests/test_gate_politica_ia.py`.
3. Antes da correção: 3 falhas.

## Evidence

- `memoria_agentica/tests/test_isolamento.py`.
- `memoria_agentica/tests/test_gate_politica_ia.py`.

## Suspected Area

Testes de memória agêntica.

## Acceptance Criteria

- [x] Testes usam os nomes reais dos campos.
- [x] Configuração de memória respeita a constraint de escopo único.
- [x] Patch aponta para `EpochAdapter` (classe), não para o atributo.
- [x] Suíte verde.

## Traceability

Spec: `docs/standards/cicd.md` (gates de PR).
Código: `memoria_agentica/models.py`.

## Resolution

Testes corrigidos e suíte verde. Nenhuma mudança de comportamento de produção.

## Agent Notes

Vale investigar por que o CI não pegou esses testes: verificar se
`memoria_agentica/tests` está no escopo do job `test` e se o `DATABASE_URL` do
CI aponta para o serviço Postgres correto.
