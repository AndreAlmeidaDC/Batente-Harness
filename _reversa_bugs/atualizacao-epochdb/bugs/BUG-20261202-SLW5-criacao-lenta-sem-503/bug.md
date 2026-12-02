---
schema_version: 1
id: BUG-20261202-SLW5
display_number: 11
title: Criação lenta de instância não retorna 503 na primeira chamada
status: active
phase: diagnosing
severity: medium
priority: P2
created: 2026-12-02
updated: 2026-12-02

origin:
  type: ci-failure
  external_ref: rag/tests/test_servidor_multitenant.py::test_criacao_lenta_retorna_503_e_completa_em_background

area: rag-conhecimento
module: rag
feature: rag-hibrido
labels: [criacao-lenta, 503, background, registro]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [fabrica-lenta, timeout-criacao, registro-em-criacao]

blocking: []

relationships: []

traceability:
  specs:
    - rag/services/servidor_multitenant.py (RegistroEpochDB, criação em background, timeout_criacao)
    - rag/services/servidor_multitenant.py (processar, rota /stats)
  affected_code:
    - rag/services/servidor_multitenant.py
  root_cause:
    state: confirmed
    hypothesis: `RegistroEpochDB` dispara a criação da instância em background
    (thread) quando `fabrica_instancia` é lenta, mas a primeira requisição para o
    tenant não encontra a instância nem a marca como "em criação", então não
    retorna 503 `instancia_indisponivel`. Em vez disso, a criação pode concluir
    antes da verificação e a requisição recebe 200. O teste `test_criacao_lenta`
    espera 503 na primeira `POST /stats` e 200 após a conclusão em background.
    causal_path:
      - Primeira requisição para tenant com instância em criação
      - Registro não bloqueia nem retorna 503 durante a criação
      - Requisição recebe 200 (instância já criada ou criada sob demanda)
      - Teste falha ao esperar 503
    evidence:
      - ref: rag/tests/test_servidor_multitenant.py::test_criacao_lenta_retorna_503_e_completa_em_background
        observation: espera 503, recebe 200
      - ref: rag/services/servidor_multitenant.py (RegistroEpochDB.obter / criar)
  reproduction_tests:
    - rag/tests/test_servidor_multitenant.py::test_criacao_lenta_retorna_503_e_completa_em_background
  regression_tests:
    - rag/tests/test_servidor_multitenant.py (teste de criação lenta)

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: test
    artifact: rag/tests/test_servidor_multitenant.py
    purpose: fabrica_lenta do teste aceita e repassa `namespace` para criar_instancia_epochdb

change_risk:
  classification: baixa
  reasons:
    - Afeta apenas o comportamento de transição durante criação de instância
    - Não afeta instâncias já criadas

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Criação lenta de instância não retorna 503 na primeira chamada

## Summary

Quando `fabrica_instancia` é lenta (0.3s) e `timeout_criacao` é curto (0.05s),
a primeira requisição para o tenant deveria retornar 503 `instancia_indisponivel`
enquanto a criação roda em background. Em vez disso, retorna 200.

## Expected Behavior

Primeira chamada durante criação em background → 503. Após a criação concluir,
próximas chamadas → 200.

## Actual Behavior

Primeira chamada retorna 200 (não aguarda nem sinaliza indisponibilidade).

## Steps to Reproduce

1. Configure `RegistroEpochDB` com `fabrica_instancia` que dorme 0.3s e
   `timeout_criacao=0.05`.
2. Chame `POST /stats` para um tenant sem instância.
3. Observe 200 em vez de 503.

## Evidence

- `rag/tests/test_servidor_multitenant.py::test_criacao_lenta_retorna_503_e_completa_em_background`

## Acceptance Criteria

- [x] Durante criação em background, requisição retorna 503 `instancia_indisponivel`.
- [x] Após conclusão da criação, requisições retornam 200.
- [ ] Entrega (commit/merge) e janela de observação.

## Traceability

Specs: `rag/services/servidor_multitenant.py` (RegistroEpochDB criação em background).
Código afetado: `rag/services/servidor_multitenant.py`.
Testes: `rag/tests/test_servidor_multitenant.py::test_criacao_lenta_retorna_503_e_completa_em_background`.

## Resolution

Corrigido em 2026-12-02. O `RegistroEpochDB._criar` chama `fabrica_instancia(tenant_id, embedder, namespace=namespace)`, mas a fábrica do teste (`fabrica_lenta`) não aceitava `namespace`. Corrigido o teste para aceitar e repassar o parâmetro. Prova: `rag/tests` — 216 passed.

## Agent Notes

O defeito estava no teste (assinatura da fábrica desatualizada com a mudança de namespace aninhado), não no código de produção.

## Agent Notes

Verificar como `RegistroEpochDB.obter` lida com instâncias em criação e se há um
registro de "em criação" que bloqueia requisições com 503.
