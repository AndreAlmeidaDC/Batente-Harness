---
schema_version: 1
id: BUG-20261129-SANDBOX-002
display_number: 1
title: Testes de sandbox passam string "tenant-a" em campo tenant_id (UUID)
status: active
phase: delivering
severity: low
priority: P3
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: ferramentas
module: ferramentas
feature: sandbox-de-arquivos
labels: [testes, uuid]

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
    - _reversa_sdd/ferramentas_os/design.md
  affected_code:
    - ferramentas/tests/test_resolver_caminho.py
    - ferramentas/tests/test_toctou.py
  root_cause:
    state: confirmed
    hypothesis: Os testes criam `RaizAutorizada` com `tenant_id="tenant-a"` (string), mas o campo é `UUIDField` com FK para `multi_tenant_tenant`; `to_python` falha ao converter.
    causal_path:
      - _criar_raiz(tmp_path, "tenant-a", ...)
      - RaizAutorizada.objects.create(tenant_id="tenant-a")
      - UUIDField.to_python levanta ValueError
    evidence:
      - ref: ferramentas/tests/test_resolver_caminho.py (_criar_raiz)
        observation: tenant_id="tenant-a" string em campo UUID
      - ref: ferramentas/tests/test_toctou.py (_criar_raiz)
        observation: mesma assinatura
  reproduction_tests:
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_raiz_inativa_bloqueado
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado
  regression_tests:
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_raiz_inativa_bloqueado
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado
    - ferramentas/tests/test_toctou.py::test_lock_exclusivo_adquire_e_libera

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: ferramentas/tests/test_resolver_caminho.py
    purpose: Usar uuid.uuid4() como tenant_id (incluindo criar o Tenant para FK) e usar tenant_id real no filtro de isolamento.
  - id: CHG-002
    kind: test
    artifact: ferramentas/tests/test_toctou.py
    purpose: Usar uuid.uuid4() como tenant_id (incluindo criar o Tenant para FK).

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed

---

# Testes de sandbox passam string "tenant-a" em campo tenant_id (UUID)

## Summary

`_criar_raiz` passava a string literal `"tenant-a"` como `tenant_id`, mas o campo
`tenant_id` de `RaizAutorizada` é `UUIDField` com FK para `multi_tenant_tenant`.
A criação do registro falhava antes de exercer a lógica de resolução de caminho.

## Expected Behavior

Os testes criam a raiz com um UUID válido (e um Tenant existente) e exercem
traversal/symlink/bloqueio.

## Actual Behavior

`UUIDField.to_python("tenant-a")` levanta `ValueError`; depois da correção do
UUID, a FK reclama se o Tenant não existe.

## Steps to Reproduce

1. Rodar `pytest ferramentas/tests/test_resolver_caminho.py`.
2. `test_resolver_caminho_raiz_inativa_bloqueado` e
   `test_resolver_caminho_symlink_raiz_bloqueado` falhavam na criação da raiz.

## Evidence

- `ferramentas/tests/test_resolver_caminho.py` (`_criar_raiz`, `test_resolver_caminho_isolamento_multi_tenant`).
- `ferramentas/tests/test_toctou.py` (`_criar_raiz`).

## Suspected Area

Testes de sandbox (não código de produção).

## Acceptance Criteria

- [x] `tenant_id` é um UUID válido com Tenant correspondente.
- [ ] `test_resolver_caminho_symlink_raiz_bloqueado` (lógica de teste duvidosa: não registra o symlink como raiz autorizada).
- [ ] `test_toctou.py::test_limpar_locks_estaleiros` e `test_hash_antes_diferente_deteta_toctou` (TypeError pré-existente).

## Traceability

Código de produção: `ferramentas/caminhos.py`, `ferramentas/services/file_lock.py` (SANDBOX_BASE/LOCK_DIR aplicados).
Testes: `ferramentas/tests/test_resolver_caminho.py`, `test_toctou.py`.

## Resolution

Corrigido: `uuid.uuid4()` + `Tenant.objects.get_or_create` para FK. Restam 3
falhas que são problemas de lógica nos próprios testes (pré-existentes), não
regressão de código de produção. `closure.satisfied: false` até esses 3 testes
serem consertados ou arquivados como dívida de teste.
