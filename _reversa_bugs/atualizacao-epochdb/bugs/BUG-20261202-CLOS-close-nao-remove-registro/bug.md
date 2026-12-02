---
schema_version: 1
id: BUG-20261202-CLOS
display_number: 10
title: POST /close não remove o tenant do registro de instâncias ativas
status: active
phase: diagnosing
severity: medium
priority: P2
created: 2026-12-02
updated: 2026-12-02

origin:
  type: ci-failure
  external_ref: rag/tests/test_servidor_multitenant.py::test_close_remove_a_instancia_do_registry

area: rag-conhecimento
module: rag
feature: rag-hibrido
labels: [close, registro, instancia]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [close-rota, registro-esquecer]

blocking: []

relationships: []

traceability:
  specs:
    - rag/services/servidor_multitenant.py (processar, rota /close, linha 410-411)
    - rag/services/servidor_multitenant.py (RegistroEpochDB.esquecer)
  affected_code:
    - rag/services/servidor_multitenant.py
  root_cause:
    state: confirmed
    hypothesis: `processar` chama `self._registro.esquecer(tenant_id)` apenas
    _depois_ de `_despachar(instancia, caminho, dados)` ter sucesso. Se a rota
    `/close` não é despachada como esperado (ex.: `Unknown route`, exceção, ou o
    `_despachar` não reconhece `/close`), `esquecer` nunca é executado e o tenant
    permanece em `tenants_ativos`. Além disso, após `/close`, a próxima chamada
    `/stats` recria a instância (teste espera que ela esteja ativa novamente, o
    que é esperado), mas o registro não reflete o fechamento imediato.
    causal_path:
      - POST /close chega ao servidor
      - _despachar pode não reconhecer a rota /close
      - esquecer() nunca é chamado
      - tenant permanece em tenants_ativos
    evidence:
      - ref: rag/tests/test_servidor_multitenant.py::test_close_remove_a_instancia_do_registry
        observation: após /close, TENANT_A ainda em registro.tenants_ativos
      - ref: rag/services/servidor_multitenant.py:410-411
        observation: esquecer só depois do _despachar bem-sucedido
  reproduction_tests:
    - rag/tests/test_servidor_multitenant.py::test_close_remove_a_instancia_do_registry
  regression_tests:
    - rag/tests/test_servidor_multitenant.py (teste de close)

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: rag/services/servidor_multitenant.py
    purpose: Usar chave (tenant_id, "") consistente em tenants_ativos, esquecer e purgar (obter já usava tupla)

change_risk:
  classification: baixa
  reasons:
    - Mudança pontual na consistência de chaves do RegistroEpochDB
    - Não afeta consultas nem indexação

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# POST /close não remove o tenant do registro de instâncias ativas

## Summary

Após `POST /close` para um tenant, `RegistroEpochDB.tenants_ativos` ainda contém
o tenant. O teste espera que o tenant saia do registro imediatamente e que uma
nova chamada `/stats` reative a instância.

## Expected Behavior

`POST /close` fecha a instância do tenant e remove-a de `tenants_ativos`. A
próxima operação para aquele tenant recria a instância (conforme o teste
`test_close_remove_a_instancia_do_registry` valida nas duas chamadas).

## Actual Behavior

O tenant permanece em `tenants_ativos` após `/close`.

## Steps to Reproduce

1. Crie `EpochDBMultiTenantServer` com um `RegistroEpochDB`.
2. Chame `POST /stats` para ativar o tenant (confirma `tenant in tenants_ativos`).
3. Chame `POST /close` para aquele tenant.
4. Observe que `tenant` ainda está em `tenants_ativos`.

## Evidence

- `rag/tests/test_servidor_multitenant.py::test_close_remove_a_instancia_do_registry`

## Acceptance Criteria

- [x] Após `/close`, `tenant not in registro.tenants_ativos`.
- [x] Após `/close`, nova chamada `/stats` reativa o tenant (`tenant in tenants_ativos`).
- [ ] Entrega (commit/merge) e janela de observação.

## Traceability

Specs: `rag/services/servidor_multitenant.py` (processar rota /close, RegistroEpochDB).
Código afetado: `rag/services/servidor_multitenant.py`.
Testes: `rag/tests/test_servidor_multitenant.py::test_close_remove_a_instancia_do_registry`.

## Resolution

Corrigido em 2026-12-02. `obter` armazena slots com chave `(tenant_id, namespace)` (tupla), mas `esquecer`/`purgar`/`tenants_ativos` usavam a string `tenant_id` como chave — nunca encontravam o slot. Corrigido: `tenants_ativos` extrai `chave[0]`; `esquecer` e `purgar` usam a chave `(tenant_id, "")`. Prova: `rag/tests` — 216 passed.

## Agent Notes

Causa raiz: introdução do suporte a namespace aninhado na chave do registro (linha 186) sem atualizar os consumidores da chave.

## Agent Notes

Investigar se `_despachar` reconhece a rota `/close` e se `esquecer` é alcançado.
