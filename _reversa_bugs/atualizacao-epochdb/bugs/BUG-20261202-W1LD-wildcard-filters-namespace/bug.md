---
schema_version: 1
id: BUG-20261202-W1LD
display_number: 9
title: Wildcard de namespace em filters.namespace não aciona validação de contexto pleno
status: active
phase: diagnosing
severity: high
priority: P1
created: 2026-12-02
updated: 2026-12-02

origin:
  type: ci-failure
  external_ref: rag/tests/test_servidor_multitenant.py

area: rag-conhecimento
module: rag
feature: rag-hibrido
labels: [wildcard, contexto-pleno, seguranca]

visibility: normal
security_suspected: true

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [filters-namespace-wildcard]

blocking: []

relationships: []

traceability:
  specs:
    - docs/rag/README.md (arquitetura EpochDB 1.14, contexto pleno / wildcard)
    - rag/services/servidor_multitenant.py (processar, linhas 380-398)
  affected_code:
    - rag/services/servidor_multitenant.py
  root_cause:
    state: confirmed
    hypothesis: `processar` lê `namespace` apenas no nível RAIZ do body (`dados.get("namespace", "")`). Os testes enviam o wildcard em `filters: {"namespace": "*"}`, então `eh_wildcard` fica sempre `False`: (1) a validação de contexto pleno nunca dispara (permite leitura agregada sem autorização — suspeita de segurança) e (2) a rota de consulta nunca aplica `namespace="*"` via filtros.
    causal_path:
      - Testes enviam wildcard em `filters.namespace`
      - `processar` só inspeciona `namespace` raiz
      - `eh_wildcard` = False em todos os cenários
      - Validação de contexto pleno pulada; filtro wildcard não repassado
    evidence:
      - ref: rag/tests/test_servidor_multitenant.py::test_wildcard_sem_agente_id_retorna_403
        observation: envia filters.namespace=* sem agente_id, espera 403, recebe 200
      - ref: rag/services/servidor_multitenant.py:381-382
        observation: namespace = dados.get("namespace", "") ; eh_wildcard = namespace in ("*", "all")
  reproduction_tests:
    - rag/tests/test_servidor_multitenant.py::test_wildcard_retorna_dados_de_todos_os_namespaces_do_tenant
    - rag/tests/test_servidor_multitenant.py::test_wildcard_nao_cruza_fronteira_do_tenant
    - rag/tests/test_servidor_multitenant.py::test_wildcard_sem_agente_id_retorna_403
  regression_tests:
    - rag/tests/test_servidor_multitenant.py (todos os testes wildcard)

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: rag/services/servidor_multitenant.py
    purpose: Reconhecer wildcard em filters.namespace (além de namespace raiz); fail-closed quando verificar_contexto_pleno não está configurado; não filtrar por namespace quando wildcard

change_risk:
  classification: media
  reasons:
    - Afeta autorização de contexto pleno (camada de segurança do RAG)
    - Mudança no servidor multitenant impacta todos os tenants

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Wildcard de namespace em filters.namespace não aciona validação de contexto pleno

## Summary

O servidor multitenant do RAG (`EpochDBMultiTenantServer.processar`) só reconhecia
o wildcard de namespace (`*` / `all`) quando vem no campo `namespace` no nível
raiz do body da requisição. Quando o cliente envia o wildcard em
`filters: {"namespace": "*"}`, o servidor não detectava `eh_wildcard`, pulava a
validação de contexto pleno e não aplicava o filtro agregado.

## Expected Behavior

Conforme a documentação do EpochDB 1.14 (docs/rag/README.md), o namespace wildcard
deve ser reconhecido independentemente de vir em `namespace` raiz ou em
`filters.namespace`, e deve:
1. Exigir autorização de contexto pleno (`verificar_contexto_pleno`) antes de
   agregar namespaces — sem agente autorizado, retorna 403.
2. Repassar `namespace="*"` nos filtros para a consulta do EpochDB.

## Actual Behavior

- `test_wildcard_sem_agente_id_retorna_403`: envia `filters.namespace=*` sem
  `agente_id`, espera 403, recebe 200 (proteção pulada).
- `test_wildcard_retorna_dados_de_todos_os_namespaces_do_tenant`: espera 403
  (sem `verificar_contexto_pleno` configurado), recebe 200.
- `test_wildcard_nao_cruza_fronteira_do_tenant`: espera dados só do tenant A,
  recebe vazio (wildcard não aplicado).

## Suspeita de segurança

Sim. Um cliente pode enviar `filters: {"namespace": "*"}` e obter leitura agregada
de todos os namespaces do tenant sem passar pela checagem de `verificar_contexto_pleno`.
Isso é bypass de autorização de contexto pleno.

## Steps to Reproduce

1. Configure `EpochDBMultiTenantServer` com `verificar_contexto_pleno` que autorize
   apenas `agente-supervisor`.
2. Envie `POST /query` com `{"text": "x", "filters": {"namespace": "*"}}`, header
   `X-Tenant` válido, sem `agente_id`.
3. Observe 200 em vez de 403.

## Evidence

- `tmp/opencode/rag_fix1.log` (6 falhas remanescentes após a rodada inicial)
- `rag/tests/test_servidor_multitenant.py` (3 testes wildcard)

## Acceptance Criteria

- [x] `filters.namespace` igual a `"*"` ou `"all"` é reconhecido como wildcard.
- [x] Wildcard sem `agente_id` autorizado retorna 403 `contexto_pleno_nao_autorizado`.
- [x] Wildcard autorizado não filtra por namespace (retorna todos do tenant).
- [x] Isolamento por tenant preservado (dados de outro tenant não vazam).
- [ ] Entrega (commit/merge) e janela de observação.

## Traceability

Specs: `docs/rag/README.md` (arquitetura EpochDB 1.14), `rag/services/servidor_multitenant.py` (processar).
Código afetado: `rag/services/servidor_multitenant.py`.
Testes: `rag/tests/test_servidor_multitenant.py` (3 testes wildcard).

## Resolution

Corrigido em 2026-12-02. `processar` agora lê o wildcard tanto de `namespace`
(raiz) quanto de `filters.namespace`. Quando `verificar_contexto_pleno is None`, o
wildcard é recusado por padrão (fail-closed, 403). Quando autorizado, o filtro de
namespace é removido para que o EpochDB retorne todos os documentos do tenant.
Prova: `rag/tests` — 216 passed (incluindo os 3 testes wildcard).

## Agent Notes

Suspeita de segurança confirmada: sem a correção, `filters.namespace=*` bypassava a
autorização de contexto pleno.

