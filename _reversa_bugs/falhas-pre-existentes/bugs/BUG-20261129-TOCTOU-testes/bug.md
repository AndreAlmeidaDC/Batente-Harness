---
schema_version: 1
id: BUG-20261129-TOCTOU
display_number: 6
title: Testes de TOCTOU/locks com problemas de lógica (pré-existentes)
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
feature: toctou-lock
labels: [testes, toctou, lock]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-testes-toctou]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/ferramentas_os/design.md
  affected_code:
    - ferramentas/tests/test_toctou.py
  root_cause:
    state: confirmed
    hypothesis: Eram DOIS bugs de produção, não apenas lógica de teste. (1) limpar_locks_estaleiros chamava Path.iterdir("*.lock"), que não aceita padrão, e levantava TypeError — a limpeza nunca funcionou. (2) escrever_arquivo/excluir_arquivo passavam o UUID do tenant em tenant= (FK espera instância), levantando ValueError em toda escrita. O teste ainda usava agent_id/session_id inválidos (int e string, não UUID), mascarando o segundo bug.
    causal_path:
      - file_lock.py usa iterdir com padrão (API incorreta)
      - tools de escrita/exclusão passam UUID string em campo FK
      - teste monta contexto com ids que não existem em AgentTemplate/AgentSession
      - TypeError e ValueError derrubam os testes
    evidence:
      - ref: ferramentas/services/file_lock.py
        observation: Path.iterdir() takes 1 positional argument but 2 were given
      - ref: ferramentas/services/tools_escrita.py
        observation: Cannot assign UUID string to PacoteMudancas.tenant (FK)
  reproduction_tests:
    - ferramentas/tests/test_toctou.py::test_limpar_locks_estaleiros
    - ferramentas/tests/test_toctou.py::test_hash_antes_diferente_deteta_toctou
  regression_tests:
    - ferramentas/tests/test_toctou.py::test_limpar_locks_estaleiros
    - ferramentas/tests/test_toctou.py::test_hash_antes_diferente_deteta_toctou

spec_verdict: spec-correta

change_set:
  - chg: CHG-001
    type: code
    artifact: ferramentas/services/file_lock.py
    purpose: Trocar Path.iterdir("*.lock") por Path.glob("*.lock")
  - chg: CHG-002
    type: code
    artifact: ferramentas/services/tools_escrita.py
    purpose: Passar tenant_id/department_id (UUID) em vez de tenant= (instância)
  - chg: CHG-003
    type: code
    artifact: ferramentas/services/tools_exclusao.py
    purpose: Mesmo ajuste de FK em PacoteMudancas e FileOperationLog
  - chg: CHG-004
    type: test
    artifact: ferramentas/tests/test_toctou.py
    purpose: Criar AgentTemplate/AgentSession reais e cobrir exclusão (FK por id)

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Testes de TOCTOU/locks com problemas de lógica (pré-existentes)

## Summary

Os testes `test_limpar_locks_estaleiros` e `test_hash_antes_diferente_deteta_toctou` falham com `TypeError` — problemas de lógica nos próprios testes, não regressão de código de produção.

## Expected Behavior

Os testes devem exercer a limpeza de locks estaleiros e a detecção de TOCTOU por hash.

## Actual Behavior

`TypeError` nos testes.

## Steps to Reproduce

1. Rodar `pytest ferramentas/tests/test_toctou.py`.
2. Os dois testes falham com TypeError.

## Evidence

- `ferramentas/tests/test_toctou.py`.

## Suspected Area

Testes de TOCTOU/locks (não código de produção).

## Acceptance Criteria

- [ ] Testes corrigidos ou arquivados como dívida de teste.

## Traceability

Testes: `ferramentas/tests/test_toctou.py`.

## Resolution

Corrigido em 2026-12-02. Os dois TypeErrors eram sintoma de bugs reais de
produção:

1. `limpar_locks_estaleiros` usava `Path.iterdir("*.lock")` (API inválida) e
   nunca removia lock algum; agora usa `Path.glob("*.lock")`.
2. As tools de escrita/exclusão gravavam `tenant=<uuid string>` em FK; agora
   usam `tenant_id=<uuid>` e `department_id=<uuid>`.

O teste de hash passou a criar `AgentTemplate`/`AgentSession` reais, e foi
adicionado `test_excluir_arquivo_registra_fk_por_id` para cobrir o caminho de
exclusão (PacoteMudancas + FileOperationLog).

Prova: `ferramentas/tests/` — 169 passed.

## Agent Notes

O diagnóstico anterior ("problema de lógica nos testes") estava incompleto:
os testes estavam frágeis, mas o código de produção também falhava. A
cobertura nova impede que o padrão `tenant=<string>` volte.
