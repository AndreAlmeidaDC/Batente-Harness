---
schema_version: 1
id: BUG-20261202-PURG
display_number: 12
title: Purga hard não zera os dados do tenant alvo na consulta imediata
status: active
phase: diagnosing
severity: medium
priority: P2
created: 2026-12-02
updated: 2026-12-02

origin:
  type: ci-failure
  external_ref: rag/tests/test_purge_tenant.py::test_purge_zera_os_dados_do_tenant_alvo

area: rag-conhecimento
module: rag
feature: rag-hibrido
labels: [purga, hard, tenant, isolamento]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [purga-hard, indice-em-memoria, consulta-apos-purga]

blocking: []

relationships: []

traceability:
  specs:
    - rag/services/servidor_multitenant.py (_purgar, RegistroEpochDB.purgar)
    - rag/services/backend_epochdb.py (RepositorioRagEpochDB, limpeza de índice)
  affected_code:
    - rag/services/servidor_multitenant.py
    - rag/services/backend_epochdb.py
  root_cause:
    state: confirmed
    hypothesis: Após `POST /purge` com `hard=True`, o diretório do tenant é
    removido do disco (`assert not (diretorio / "tenants" / TENANT_A).exists()
    passa`), mas `_consultar(servidor, TENANT_A)` ainda retorna 1 item. A instância
    do tenant permanece em memória no `RegistroEpochDB` com o índice populado, e a
    consulta lê desse índice em memória em vez de reabrir (ou encontrar vazio) do
    disco. A purga não invalida/remove a instância em memória.
    causal_path:
      - POST /purge hard=True remove diretório do disco
      - Instância do tenant continua no RegistroEpochDB (em memória)
      - Consulta lê do índice em memória, ainda populado
      - Retorna dados que já deveriam ter sido zerados
    evidence:
      - ref: rag/tests/test_purge_tenant.py::test_purge_zera_os_dados_do_tenant_alvo
        observation: após purge, _consultar(TENANT_A) ainda retorna 1 item
      - ref: rag/services/servidor_multitenant.py:_purgar (linha 424: registro.purgar)
  reproduction_tests:
    - rag/tests/test_purge_tenant.py::test_purge_zera_os_dados_do_tenant_alvo
  regression_tests:
    - rag/tests/test_purge_tenant.py (testes de purga)

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: rag/services/servidor_multitenant.py
    purpose: purgar usa chave (tenant_id, "") para pop do slot (obter armazena com tupla)

change_risk:
  classification: baixa
  reasons:
    - Afeta apenas o fluxo de purga de tenant
    - Não afeta consultas normais nem indexação

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Purga hard não zera os dados do tenant alvo na consulta imediata

## Summary

Após `POST /purge` com `hard=True` para um tenant, o diretório do tenant é removido
do disco, mas `_consultar(servidor, TENANT_A)` ainda retorna os dados do tenant.
A instância em memória não é invalidada pela purga.

## Expected Behavior

Após purga hard, consulta para aquele tenant deve retornar lista vazia (dados
zerados).

## Actual Behavior

Consulta após purga ainda retorna os dados populados antes da purga.

## Steps to Reproduce

1. Insira dados para tenant A e tenant B.
2. Chame `POST /purge` com `{"tenant": TENANT_A, "hard": True}`.
3. Chame consulta para TENANT_A.
4. Observe que ainda retorna dados (esperava []).

## Evidence

- `rag/tests/test_purge_tenant.py::test_purge_zera_os_dados_do_tenant_alvo`

## Acceptance Criteria

- [x] Após `/purge hard=True`, consulta para o tenant retorn [] (zerado).
- [x] Dados de outros tenants não são afetados pela purga.
- [ ] Entrega (commit/merge) e janela de observação.

## Traceability

Specs: `rag/services/servidor_multitenant.py` (_purgar), `rag/services/backend_epochdb.py` (limpeza de índice).
Código afetado: `rag/services/servidor_multitenant.py`, `rag/services/backend_epochdb.py`.
Testes: `rag/tests/test_purge_tenant.py::test_purge_zera_os_dados_do_tenant_alvo`.

## Resolution

Corrigido em 2026-12-02. `obter` armazena slots com chave `(tenant_id, namespace)` (tupla), mas `purgar` usava a string `tenant_id` como chave para `pop` — nunca encontrava o slot, então a instância em memória não era invalidada. Corrigido: `purgar` usa a chave `(tenant_id, "")`. Prova: `rag/tests` — 216 passed.

## Agent Notes

Causa raiz: mesma inconsistência de chave do registro (chave tupla vs string) que afetou `esquecer` e `tenants_ativos`.

## Agent Notes

Verificar se `RegistroEpochDB.purgar` remove a instância do registro em memória e
se a instância EpochDB fecha/libera o índice.
