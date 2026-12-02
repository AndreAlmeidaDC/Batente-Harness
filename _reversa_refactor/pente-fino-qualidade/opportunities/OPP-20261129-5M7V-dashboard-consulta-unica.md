---
schema_version: 1
id: OPP-20261129-5M7V
display_number: 1
context: pente-fino-qualidade
verb: optimize
title: Agregação de tokens do dashboard em consulta única
target:
  files:
    - interface_no_code/views/dashboard.py
  symbol: home / _coletar_tokens_por_dia
smell: N+1 de aggregate por provedor e por dia na home (7 × N consultas)
roi:
  confidence: green
  impact: A home é a página inicial após o login; o laço rodava um aggregate por provedor e por dia, além do aggregate de "outros".
  cost: low
  est_return: Reduz ~35 consultas para 1 na carga do dashboard.
state: applied
traceability:
  soul: []
  specs:
    - _reversa_sdd/front-end/03-especificacao-telas-e-componentes.md
---

O laço de 7 dias executava `custos_dia.filter(provedor__icontains=p).aggregate(...)`
para cada provedor ativo e mais um aggregate para "outros". Com 4 provedores,
eram 35 consultas por carregamento da home.

A transformação extrai `_coletar_tokens_por_dia`, faz uma única agregação por
`(dia, provedor)` com `TruncDate` e reproduz em Python o mesmo `icontains` e a
mesma regra de "outros". O comportamento observável (tokens por dia, total,
máximo) é idêntico.
