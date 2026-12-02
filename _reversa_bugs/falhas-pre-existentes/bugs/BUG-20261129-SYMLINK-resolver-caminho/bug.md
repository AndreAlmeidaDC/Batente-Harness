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
updated: 2026-12-02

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
    hypothesis: Duas falhas somadas. (1) A checagem de raiz-symlink em caminhos.py resolvia o caminho ANTES de comparar, então nunca detectava que a raiz configurada era um link; o bloco era inócuo. (2) O teste criava o symlink mas registrava tmp_path como raiz, então nem exercitava o cenário que descrevia.
    causal_path:
      - RaizAutorizada aponta para um symlink (ou o teste não aponta)
      - resolver_caminho resolve o link e perde a informação de que era symlink
      - bloqueio nunca ocorre pelo motivo esperado
    evidence:
      - ref: ferramentas/caminhos.py
        observation: checagem comparava cand.parent após resolve, sem is_symlink()
      - ref: ferramentas/tests/test_resolver_caminho.py
        observation: symlink criado fora do banco de raízes
  reproduction_tests:
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado
  regression_tests:
    - ferramentas/tests/test_resolver_caminho.py::test_resolver_caminho_symlink_raiz_bloqueado

spec_verdict: spec-correta

change_set:
  - chg: CHG-001
    type: code
    artifact: ferramentas/caminhos.py
    purpose: Recusar raiz autorizada configurada como symlink (fail closed) e exigir diretório
  - chg: CHG-002
    type: test
    artifact: ferramentas/tests/test_resolver_caminho.py
    purpose: Registrar o próprio symlink como RaizAutorizada no cenário do teste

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

Corrigido em 2026-12-02. `resolver_caminho` agora verifica
`Path(caminho_absoluto).is_symlink()` antes de resolver: se a única raiz
ativa do escopo for um link, levanta `CaminhoBloqueado` (fail closed, com
`SecurityEvent`). Raízes reais continuam aceitas; a checagem morta anterior
foi removida.

O teste passou a registrar o próprio symlink como `RaizAutorizada`, que é o
cenário que ele dizia cobrir.

Prova: `ferramentas/tests/test_resolver_caminho.py` — 6 passed.

## Agent Notes

Mudança de comportamento deliberada: raiz configurada como symlink deixa de
ser seguida. Se um deploy legítimo usar link para a raiz autorizada, a
configuração deve apontar para o caminho real. A decisão segue o nome e o
docstring do próprio teste ("deve ser ignorada/bloqueada").
