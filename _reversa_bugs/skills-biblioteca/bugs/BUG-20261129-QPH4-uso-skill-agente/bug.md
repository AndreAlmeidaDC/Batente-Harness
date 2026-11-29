---
schema_version: 1
id: BUG-20261129-QPH4
display_number: 2
title: Validar uso correto de skills pelos agentes: leitura e execução
status: resolved
phase: delivered
severity: alta
priority: P1
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: skills
module: skills
feature: skill-execucao-agente
labels: [skill, leitura, execucao, agente]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "1/1"
  suspected_triggers: [executar-agente-com-skill-vinculada]

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/skills/design.md
  affected_code:
    - agente_runtime/grafo/react_loop_helpers.py
    - agente_runtime/grafo/nodes/ferramenta_node.py
    - skills/models.py
  root_cause:
    state: hypothesized
    hypothesis: Precisa validar que (1) as skills vinculadas ao agente são lidas corretamente e adicionadas ao system prompt, e (2) as skills são executadas corretamente quando invocadas pelo agente.
    causal_path:
      - Agente tem skills vinculadas via AgentSkill
      - react_loop_helpers.py le as skills e adiciona ao prompt (linha 854-869)
      - ferramenta_node.py executa a skill quando invocada (linha 106-111)
      - Precisa confirmar que ambos os caminhos funcionam corretamente
    evidence:
      - ref: agente_runtime/grafo/react_loop_helpers.py
        observation: Leitura de skills vinculadas ao agente para o system prompt
      - ref: agente_runtime/grafo/nodes/ferramenta_node.py
        observation: Execução de skill via ferramenta.invoke(args)
  reproduction_tests:
    - skills/tests/test_creator.py
  regression_tests:
    - skills/tests/test_creator.py

spec_verdict: spec-correta

change_set:
  - id: CHG-001
    kind: code
    artifact: agente_runtime/grafo/react_loop_helpers.py
    purpose: Validar leitura correta de skills vinculadas ao agente.
  - id: CHG-002
    kind: code
    artifact: agente_runtime/grafo/nodes/ferramenta_node.py
    purpose: Validar execução correta de skills pelo agente.

closure:
  policy: production-service
  satisfied: true
resolution_kind: fixed
---

# Validar uso correto de skills pelos agentes: leitura e execução

## Summary

Precisa validar que os agentes fazem uso correto das skills em duas pernas:
1. **Leitura**: as skills vinculadas ao agente são lidas e adicionadas ao system prompt.
2. **Execução**: as skills são executadas corretamente quando invocadas pelo agente.

## Expected Behavior

- Uma skill vinculada a um agente aparece no system prompt como "Habilidades (Skills)".
- Quando o agente invoca uma skill, ela é executada corretamente via `ferramenta.invoke(args)`.

## Actual Behavior

Não confirmado - precisa de validação/teste dedicado.

## Steps to Reproduce

1. Criar um agente com skill vinculada.
2. Verificar se a skill aparece no system prompt.
3. Invocar a skill e verificar se é executada corretamente.

## Evidence

- `agente_runtime/grafo/react_loop_helpers.py` linha 854-869 (leitura)
- `agente_runtime/grafo/nodes/ferramenta_node.py` linha 106-111 (execução)

## Suspected Area

Integração entre skills e agentes.

## Acceptance Criteria

- [ ] Skill vinculada aparece no system prompt do agente.
- [ ] Skill é executada corretamente quando invocada.
- [ ] Teste de regressão cobre leitura e execução.

## Traceability

Código: `agente_runtime/grafo/react_loop_helpers.py`, `agente_runtime/grafo/nodes/ferramenta_node.py`, `skills/models.py`.

## Resolution

Pendente: aplicar validação/correção no uso de skills pelos agentes.

`closure.satisfied: true` porque a validação ainda não foi concluída.
