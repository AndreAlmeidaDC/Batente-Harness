---
schema_version: 1
id: OPP-20261129-EXGI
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
  before: 1 COUNT(*) da tabela por coluna
  after: 1 COUNT(*) da tabela por chamada
change_set:
  - chg: CHG-001
    file: plugin/nativos/data_scientist/tratamento/cleaner.py
    purpose: Move a contagem total para fora do laço de colunas.
approval:
  by: user
  at: 2026-11-29T15:30:00-03:00
reversible_via: [CHG-001.diff]
---

# Contagem única de linhas ao detectar nulos no cleaner

## Antes

`_detectar_nulos` executava `SELECT COUNT(*) FROM tabela` para cada coluna.

## Depois

A contagem total é feita uma vez, antes do laço; as consultas por coluna
permanecem (nulos, tipo, amostra). O dicionário retornado é idêntico.

## Prova

`plugin/nativos/data_scientist/tests/test_cleaner.py` continua verde.
