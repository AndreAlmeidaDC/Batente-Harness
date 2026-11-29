---
schema_version: 1
id: BUG-20261129-6YCR
display_number: 2
title: Supersede grava vínculo invertido e camada semântica usa namespace divergente
status: active
phase: delivering
severity: medium
priority: P2
created: 2026-11-29
updated: 2026-11-29

origin:
  type: inspection
  external_ref: null

area: seguranca-governanca
module: memoria
feature: isolamento-tenant
labels: [supersessao, consistencia]

visibility: normal
security_suspected: false

reproduction:
  classification: deterministic
  rate: "2/2"
  suspected_triggers: []

blocking: []

relationships: []

traceability:
  specs:
    - _reversa_sdd/memoria_agentica/design.md
    - _reversa_sdd/addenda/011-memoria-agentica-correcao-2026-11.md
  affected_code:
    - memoria_agentica/services/epoch_adapter.py
    - memoria_agentica/camadas/semantic.py
  root_cause:
    state: confirmed
    hypothesis: O adapter gravava superseded_by no registro novo (invertendo o sentido do campo) e a camada semântica criava um adapter local com namespace nível:agente, diferente do nível:agente:usuario da fachada.
    causal_path:
      - supersede() chamava remember() com metadados["superseded_by"] = old_id
      - SemanticMemory.superseder criava EpochAdapter com namespace próprio
      - o fato novo era gravado num namespace que recuperar() não consultava
    evidence:
      - ref: memoria_agentica/services/epoch_adapter.py
        observation: superseded_by apontava do novo para o antigo
      - ref: memoria_agentica/camadas/semantic.py
        observation: adapter local com namespace divergente da fachada
    code_refs:
      - file: memoria_agentica/services/epoch_adapter.py
        symbol: supersede
        commit: a615e68
      - file: memoria_agentica/camadas/semantic.py
        symbol: SemanticMemory.superseder
        commit: a615e68
  reproduction_tests:
    - memoria_agentica/tests/test_epoch_adapter.py::TestEpochAdapter::test_supersede_cria_novo_e_marca_antigo
  regression_tests:
    - memoria_agentica/tests/test_epoch_adapter.py::TestEpochAdapter::test_supersede_cria_novo_e_marca_antigo

spec_verdict: spec-desatualizada

change_set:
  - id: CHG-001
    kind: code
    artifact: memoria_agentica/services/epoch_adapter.py
    purpose: Novo recebe supersedes=old_id; antigo recebe superseded_by=new_id no mesmo update.
  - id: CHG-002
    kind: code
    artifact: memoria_agentica/camadas/semantic.py
    purpose: Usa o adapter da fachada, no mesmo namespace da leitura.
  - id: CHG-003
    kind: test
    artifact: memoria_agentica/tests/test_epoch_adapter.py
    purpose: Prova a direção do vínculo e a presença de _deleted no antigo.
  - id: CHG-004
    kind: specification
    artifact: _reversa_sdd/addenda/011-memoria-agentica-correcao-2026-11.md
    purpose: Corrige a redação do design sobre a direção de superseded_by.

closure:
  policy: production-service
  satisfied: false
resolution_kind: fixed
---

# Supersede grava vínculo invertido e camada semântica usa namespace divergente

## Summary

Dois defeitos no mesmo fluxo de supersessão: o registro novo era gravado com
`superseded_by = old_id` (sentido invertido em relação ao modelo Django
`MemoriaNota.superseded_by`, que significa "quem me substituiu") e a camada
semântica criava um adapter próprio com namespace diferente do usado na leitura.

## Expected Behavior

Ao substituir um fato, o antigo fica `_deleted` e aponta para o novo
(`superseded_by = new_id`); o novo aponta para o antigo (`supersedes = old_id`).
O fato novo precisa ser visível para `recuperar()`.

## Actual Behavior

O novo apontava para o antigo, e o fato novo era gravado em
`nivel:agente` enquanto a leitura consultava `nivel:agente:usuario`.

## Steps to Reproduce

1. Chamar `EpochAdapter.supersede(old_id, "novo conteúdo")`.
2. Inspecionar os metadados do registro criado: antes traziam
   `superseded_by=old_id`.
3. Chamar `SemanticMemory.superseder(...)` e depois `recuperar(...)`: o fato novo
   não aparecia.

## Evidence

- `memoria_agentica/services/epoch_adapter.py` — `supersede`.
- `memoria_agentica/camadas/semantic.py` — `superseder`.
- `memoria_agentica/tests/test_epoch_adapter.py` — teste novo.

## Suspected Area

Adapter EpochDB e camada semântica.

## Acceptance Criteria

- [x] Registro novo recebe `supersedes=old_id`.
- [x] Registro antigo recebe `_deleted=True` e `superseded_by=new_id`.
- [x] Camada semântica grava no namespace da fachada.
- [x] Teste de regressão verde.

## Traceability

Spec: `_reversa_sdd/memoria_agentica/design.md` (redação de supersessão).
Adendo: `_reversa_sdd/addenda/011-memoria-agentica-correcao-2026-11.md`.

## Resolution

O adapter passou a criar o novo com `supersedes` e a marcar o antigo com
`superseded_by` no mesmo `update`. A camada semântica passou a reutilizar
`self._servico.adapter`. O design original dizia "remember com superseded_by",
o que induzia a inversão; o adendo registra a correção (`spec-desatualizada`).

## Agent Notes

Consumidores que liam `metadata["superseded_by"]` no registro novo precisam
passar a ler `metadata["supersedes"]`.
