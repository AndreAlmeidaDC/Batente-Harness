---
schema_version: 1
id: OPP-20261129-VSGK
display_number: 3
context: pente-fino-qualidade
verb: optimize
title: Anonimização em lote no compliance
target:
  files:
    - observabilidade/compliance.py
  symbol: anonimizar_logs
smell: save(update_fields=["detalhe"]) por registro dentro de um laço
roi:
  confidence: green
  impact: A rotina percorre todos os eventos vencidos do tenant; um UPDATE por linha multiplica round-trips.
  cost: low
  est_return: Um UPDATE em lote (batch 500) por execução, mesma saída.
state: applied
traceability:
  soul: []
  specs:
    - _reversa_sdd/observabilidade/design.md
---

O laço chamava `evento.save(update_fields=["detalhe"])` para cada evento
alterado. A transformação acumula os objetos e aplica
`bulk_update(..., batch_size=500)`, preservando exatamente os mesmos registros e
o mesmo conteúdo. O contador continua sendo o número de registros alterados.
