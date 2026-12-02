---
schema_version: 1
id: OPP-20261129-VSGK
verb: optimize
state: applied
safety_net:
  kind: existing
  green_before: true
  green_after: true
preservation:
  method: tests
  evidence:
    - CHG-001.diff
    - before-after/measurement.md
measurement:
  before: 1 UPDATE por evento alterado (N round-trips)
  after: 1 bulk_update em lotes de 500
change_set:
  - chg: CHG-001
    file: observabilidade/compliance.py
    purpose: Acumula eventos alterados e aplica bulk_update.
approval:
  by: user
  at: 2026-11-29T15:30:00-03:00
reversible_via: [CHG-001.diff]
---

# Anonimização em lote no compliance

## Antes

`anonimizar_logs` chamava `save(update_fields=["detalhe"])` por evento.

## Depois

Os eventos alterados são acumulados e gravados com `bulk_update(batch_size=500)`.
O retorno (`count`) continua sendo o número de registros alterados e o conteúdo
gravado é o mesmo.

## Prova

`observabilidade/tests/test_compliance.py` cobre a anonimização e continua
verde; o teste de retenção por tenant também permanece verde.
