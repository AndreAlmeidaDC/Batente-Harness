---
schema_version: 1
id: OPP-20261129-IAMA
display_number: 5
context: pente-fino-qualidade
verb: simplify
title: Remover deduplicação morta na injeção de contexto
target:
  files:
    - memoria_agentica/services/fachada.py
  symbol: MemoriaService.injetar_contexto
smell: Checagem redundante de prefixo de 300 caracteres após a checagem da chave completa
roi:
  confidence: green
  impact: O prefixo era adicionado ao mesmo set junto com a chave completa, então a segunda checagem nunca bloqueava nada novo.
  cost: low
  est_return: Menos código no caminho quente de injeção e fim de falsos dedupes.
state: applied
traceability:
  soul: []
  specs:
    - _reversa_sdd/memoria_agentica/design.md
---

O bloco fazia `visto_hash = chave[:300]`, checava o prefixo no set e adicionava
os dois valores. Como `chave` já era checada antes e os dois valores entram
juntos, a checagem do prefixo era redundante — e podia descartar um conteúdo
distinto cujo texto coincidisse com os primeiros 300 caracteres de outro.

A transformação remove o prefixo e mantém apenas a chave normalizada.
