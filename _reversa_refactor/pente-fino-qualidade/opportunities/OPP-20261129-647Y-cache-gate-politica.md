---
schema_version: 1
id: OPP-20261129-647Y
display_number: 2
context: pente-fino-qualidade
verb: optimize
title: Cache do gate de política de IA por instância de memória
target:
  files:
    - memoria_agentica/services/fachada.py
  symbol: MemoriaService._verificar_politica_ia
smell: Consulta EXISTS repetida em cada camada de memória no mesmo turno
roi:
  confidence: green
  impact: Um turno de chat chama o gate em injetar_contexto e em cada armazenar_*; a política não muda no meio da requisição.
  cost: low
  est_return: Uma consulta por requisição em vez de uma por camada.
state: applied
traceability:
  soul: []
  specs:
    - docs/politica-ia-canvas-e-enforcement.md#2-enforcement-fail-closed-em-tempo-de-execução
---

`_verificar_politica_ia` executava `PoliticaIA.objects.filter(...).exists()` em
toda chamada. A fachada é criada por requisição, então o resultado é estável
durante o turno.

A transformação adiciona cache por instância (`_politica_ia_ativa`). O caminho
de exceção continua fail-closed e o cache não mascara mudanças entre
requisições, porque cada requisição cria uma nova `MemoriaService`.
