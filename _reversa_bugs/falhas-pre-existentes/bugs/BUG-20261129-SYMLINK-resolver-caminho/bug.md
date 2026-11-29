---
schema_version: 1
id: BUG-20261129-SYMLINK
display_number: 7
title: Teste de symlink raiz com lógica duvidosa (pré-existente)
status: active
phase: delivering
severity: baixa
priority: P3
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: ferramentas
module: ferramentas
feature: sandbox-caminho
labels: [testes, symlink, sandbox]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-teste-resolver-caminho]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/ferramentas_os/design.md
  affected_code:
    - ferramentas/tests/test_resolver_caminho.py
  root_cause:
    state: confirmed
    hypothesis: O teste test_resolver_caminho_symlink_raiz_bloqueado cria um symlink que NAO é registrado como raiz autorizada no banco, então a lógica de bloqueio nao é exercida como o teste pretende. Problema de logica do teste, nao regressao de codigo de producao.
    causal_path:
      - Teste cria symlink fora do banco de raizes autorizadas
      - resolver_caminho nao encontra o symlink como raiz autorizada
      - Bloqueio acontece por motivo diferente do esperado pelo teste
    evidence:
      - ref: ferramentas/tests/test_resolver_caminho.py
        observation: Symlink nao registrado como RaizAutorizada
  reproduction_tests:
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado
  regression_tests:
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado

spec_verdict: spec-correta

change_set: []

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Teste de symlink raiz com lógica duvidosa (pré-existente)

## Summary

O teste `test_resolver_caminho_symlink_raiz_bloqueado` cria um symlink que não está registrado como `RaizAutorizada` no banco, então o bloqueio não é exercido como o teste pretende. É um problema de lógica do teste, não regressão de código de produção.

## Expected Behavior

O teste deve exercer o bloqueio de symlink raiz escapante.

## Actual Behavior

O teste pode falhar porque o symlink não é uma raiz autorizada.

## Steps to Reproduce

1. Rodar `pytest ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado`.

## Evidence

- `ferramentas/tests/test_resolver_caminho.py`.

## Suspected Area

Teste de sandbox (não código de produção).

## Acceptance Criteria

- [ ] Teste corrigido ou arquivado como dívida de teste.

## Traceability

Testes: `ferramentas/tests/test_resolver_caminho.py`.

## Resolution

Pendente: revisar a lógica do teste ou arquivar como dívida.

## Agent Notes

Não é regressão de código de produção. O código `ferramentas/caminhos.py` não foi alterado nesta sessão (exceto a adicao de SANDBOX_BASE, que nao afeta esse teste).
