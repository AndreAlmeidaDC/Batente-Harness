---
schema_version: 1
id: BUG-20261202-A2A1
display_number: 1
title: A2A não chega ao runtime do agente (sem tool, sem audit log, sem discovery)
status: active
phase: delivering
severity: high
priority: P1
created: 2026-12-02
updated: 2026-12-02

origin:
  type: inspection
  external_ref: null

area: plataforma
module: a2a_hub
feature: unclassified
labels: []

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [delegar-tarefa-sem-tool-a2a-no-toolbus]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_forward/006-a2a-hub/requirements.md#RF-06
    - _reversa_forward/006-a2a-hub/requirements.md#RF-07
    - _reversa_forward/006-a2a-hub/requirements.md#RN-03
  affected_code:
    - a2a_hub/services/bridge.py
    - ferramentas/toolbus.py
    - agente_runtime/grafo/react_loop_helpers.py
  root_cause:
    state: confirmed
    hypothesis: A feature 006 foi entregue como app isolado (UI + serviço). Não existia ponto de composição entre a2a_hub e o ToolBus, o prompt não listava os Agent Cards e o A2aDelegationLog previsto na RF-07 nunca era gravado.
    causal_path:
      - delegar_tarefa existe apenas como serviço e em testes
      - nenhuma tool do ToolBus a chama, então o LLM não consegue delegar
      - o system prompt não lista os cards ativos, então o LLM não sabe para quem delegar
      - o bridge recebe employee mas não grava A2aDelegationLog
    evidence:
      - ref: a2a_hub/services/bridge.py
        observation: delegar_tarefa não criava A2aDelegationLog
      - ref: ferramentas/toolbus.py
        observation: nenhuma tool com categoria a2a registrada
      - ref: agente_runtime/grafo/react_loop_helpers.py
        observation: system prompt sem seção de agentes A2A
  reproduction_tests:
    - a2a_hub/tests/test_tool_a2a.py
  regression_tests:
    - a2a_hub/tests/test_tool_a2a.py
    - a2a_hub/tests/test_bridge.py
    - a2a_hub/tests/test_politica_a2a.py
    - agente_runtime/tests/test_system_prompt.py

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: ferramentas/tools_a2a.py
    purpose: Tool a2a_delegar resolve o card no tenant e chama o bridge
  - id: CHG-002
    kind: code
    artifact: ferramentas/toolbus.py
    purpose: Registra a tool e trata a2a como fonte externa de risco médio
  - id: CHG-003
    kind: code
    artifact: a2a_hub/services/bridge.py
    purpose: delegar_tarefa grava A2aDelegationLog em todo desfecho
  - id: CHG-004
    kind: code
    artifact: agente_runtime/grafo/react_loop_helpers.py
    purpose: Lista Agent Cards ativos no prompt quando a tool está vinculada
  - id: CHG-005
    kind: test
    artifact: a2a_hub/tests/test_tool_a2a.py
    purpose: Registro, allowlist, isolamento, resolução e contrato da tool
  - id: CHG-006
    kind: test
    artifact: a2a_hub/tests/test_bridge.py
    purpose: Audit log em sucesso, falha, timeout e bloqueio de política
  - id: CHG-007
    kind: test
    artifact: agente_runtime/tests/test_system_prompt.py
    purpose: Listagem dos cards A2A e isolamento por tenant no prompt

change_risk:
  classification: baixa
  reasons:
    - Mudança aditiva, sem alterar contrato existente
    - Tool fora de HARNESS_TOOLS, exige allowlist explícita
    - Cobertura de teste em todos os pontos alterados

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# A2A não chega ao runtime do agente (sem tool, sem audit log, sem discovery)

## Summary

O app `a2a_hub` tem models, UI, discovery e o serviço
`a2a_hub/services/bridge.py::delegar_tarefa`, mas a delegação **não era
alcançável por um agente em execução**:

- nenhuma tool do ToolBus chamava `delegar_tarefa`;
- o system prompt do agente não listava os Agent Cards ativos, então o LLM
  não sabia para quem delegar;
- `delegar_tarefa` recebia `employee` mas nunca gravava
  `A2aDelegationLog`, violando RN-03/RF-07.

## Expected Behavior

Conforme `_reversa_forward/006-a2a-hub/requirements.md`:

- **RN-01/RF-06**: um agente deve poder delegar uma tarefa a outro agente A2A.
- **RN-03/RF-07**: toda delegação deve gerar registro em audit log.
- **RN-04**: a delegação deve respeitar o isolamento por tenant.

## Actual Behavior

O serviço existe e é testado isoladamente (52 testes verdes), mas o runtime
nunca o chama, o LLM não recebe a lista de agentes e nenhum
`A2aDelegationLog` é criado pela delegação.

## Steps to Reproduce

1. `grep -rn "delegar_tarefa" --include=*.py . | grep -v /tests/` — só a
   definição em `a2a_hub/services/bridge.py`.
2. `grep -rn "a2a" ferramentas/*.py` — nenhuma tool A2A no ToolBus.
3. Rodar `pytest a2a_hub/tests/test_tool_a2a.py` antes da correção — 15 falhas.

## Evidence

- `evidence/reproduction.md`

## Suspected Area

Composição entre `a2a_hub`, `ferramentas/toolbus.py` e
`agente_runtime/grafo/react_loop_helpers.py`.

## Acceptance Criteria

- [x] Tool `a2a_delegar` registrada e sujeita a allowlist por agente.
- [x] Resolução do Agent Card isolada por tenant.
- [x] `A2aDelegationLog` gravado em sucesso, falha, timeout e bloqueio.
- [x] System prompt lista os cards ativos quando a tool está vinculada.
- [ ] Entrega (commit/merge) e janela de observação (closure production-service).

## Traceability

Specs: `_reversa_forward/006-a2a-hub/requirements.md` (RF-06, RF-07, RN-03).
Código afetado: `a2a_hub/services/bridge.py`, `ferramentas/toolbus.py`,
`agente_runtime/grafo/react_loop_helpers.py`.
Testes de reprodução/regressão: `a2a_hub/tests/test_tool_a2a.py`,
`a2a_hub/tests/test_bridge.py`, `a2a_hub/tests/test_politica_a2a.py`,
`agente_runtime/tests/test_system_prompt.py`.

## Resolution

### Causa raiz

A feature 006 foi entregue como app isolado (UI + serviço) e a integração
com o runtime ficou como pendência explícita no checkpoint. Não existia
ponto de composição entre `a2a_hub` e o ToolBus, e o log de auditoria
previsto na RF-07 ficou apenas no contrato.

### Change set

| CHG | Tipo | Artefato | Propósito |
|-----|------|----------|-----------|
| CHG-001 | code | `ferramentas/tools_a2a.py` (novo) | Tool `a2a_delegar`: resolve o card no tenant e chama o bridge |
| CHG-002 | code | `ferramentas/toolbus.py` | Registra a tool e trata `a2a` como fonte externa (risco médio) |
| CHG-003 | code | `a2a_hub/services/bridge.py` | `delegar_tarefa` grava `A2aDelegationLog` em todo desfecho |
| CHG-004 | code | `agente_runtime/grafo/react_loop_helpers.py` | Lista os Agent Cards ativos no system prompt quando a tool está vinculada |
| CHG-005 | test | `a2a_hub/tests/test_tool_a2a.py` (novo) | Registro, allowlist, isolamento, resolução, contrato |
| CHG-006 | test | `a2a_hub/tests/test_bridge.py`, `test_politica_a2a.py` | Audit log em sucesso, falha e bloqueio |
| CHG-007 | test | `agente_runtime/tests/test_system_prompt.py` | Listagem A2A e isolamento no prompt |

### Prova

- Gate 1 (vermelho): 15 falhas antes da implementação.
- Gate 2 (verde): `a2a_hub/tests/` — 70 passed; `agente_runtime/tests/` —
  381 passed; `ferramentas/tests/` — 169 passed.
- Otimização OPP-20261202-A2A1: resolução 2 → 1 query, com prova em
  `_reversa_refactor/a2a-hub/transformations/OPP-20261202-A2A1-resolucao-card-uma-query/`.

### Veredito de spec

**spec-correta**: RN-01, RN-03/RF-07, RF-06 e RF-10 já definiam o
comportamento; o código é que não estava conectado ao runtime.

### Closure

`closure_policy: production-service` — falta a entrega (commit/merge) e a
janela de observação. Sem `DONE.md` até lá.

## Agent Notes

Proposta de taxonomia: adicionar `a2a-hub` (ou `delegacao-a2a`) à lista de
`features` em `_reversa_bugs/taxonomy.yaml`; hoje o registro usa
`unclassified` porque o termo não existe na lista controlada.

A tool fica FORA de `HARNESS_TOOLS`: delegar para agente externo é
capacidade opcional e exige allowlist. O risco é `medio` porque a categoria
`a2a` é fonte externa. O bridge registra o log em best-effort; auditoria
nunca derruba a delegação.
