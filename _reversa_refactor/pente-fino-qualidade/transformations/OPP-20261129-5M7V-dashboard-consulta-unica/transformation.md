---
schema_version: 1
id: OPP-20261129-5M7V
verb: optimize
state: applied
safety_net:
  kind: characterization
  green_before: true
  green_after: true
preservation:
  method: tests
  evidence:
    - CHG-001.diff
    - before-after/measurement.md
measurement:
  before: 7 × N + 7 aggregates (35 consultas com 4 provedores) por carga da home
  after: 1 agregação por carga da home
change_set:
  - chg: CHG-001
    file: interface_no_code/views/dashboard.py
    purpose: Extrai _coletar_tokens_por_dia e troca o laço de aggregates por uma agregação única.
  - chg: CHG-001
    file: interface_no_code/tests/test_dashboard_agregacao.py
    purpose: Caracteriza o resultado (tokens por dia/provedor) e prova a consulta única.
approval:
  by: user
  at: 2026-11-29T15:30:00-03:00
reversible_via: [CHG-001.diff]
---

# Agregação de tokens do dashboard em consulta única

## Antes

Para cada um dos 7 dias, a home executava um `aggregate` por provedor ativo e
mais um `aggregate` para "outros". Com 4 provedores, 35 consultas.

## Depois

`_coletar_tokens_por_dia` faz uma única agregação `(dia, provedor)` com
`TruncDate` e reproduz em Python a mesma semântica de `icontains` e de "outros".

## Prova

`test_agrega_por_dia_e_provedor_em_uma_consulta` cria dois provedores que casam
`openai`, um provedor desconhecido e um registro fora da janela; verifica
totais, o bucket "outro" e `len(captured_queries) == 1`. Os testes existentes da
home (`test_home_ux.py`) continuam verdes.
