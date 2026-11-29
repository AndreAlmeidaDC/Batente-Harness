---
schema_version: 1
id: OPP-20261129-EXGI
display_number: 4
context: pente-fino-qualidade
verb: optimize
title: Contagem única de linhas ao detectar nulos no cleaner
target:
  files:
    - plugin/nativos/data_scientist/tratamento/cleaner.py
  symbol: Cleaner._detectar_nulos
smell: COUNT(*) completo da tabela repetido para cada coluna
roi:
  confidence: green
  impact: O total da tabela não muda dentro do laço; em tabelas grandes o COUNT(*) por coluna domina o custo.
  cost: low
  est_return: Uma varredura de contagem por tabela em vez de uma por coluna.
state: applied
traceability:
  soul: []
  specs:
    - _reversa_sdd/plugin/design.md
---

`_detectar_nulos` executava `SELECT COUNT(*) FROM tabela` dentro do laço de
colunas. A transformação move a contagem para fora do laço, mantendo as demais
consultas por coluna (`COUNT(*) WHERE col IS NULL`, `typeof`).
