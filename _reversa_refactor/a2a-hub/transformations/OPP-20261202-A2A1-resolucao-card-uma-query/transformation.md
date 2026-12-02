---
schema_version: 1
id: OPP-20261202-A2A1
verb: optimize
state: applied
safety_net:
  kind: existing
  green_before: true
  green_after: true
preservation:
  method: tests
  evidence:
    - before-after/measurement.md
measurement:
  before: "2 queries (iexact sem resultado + icontains) e ~0,30 ms no caminho parcial"
  after: "1 query (OR + Case/When) e ~0,18 ms no caminho parcial"
change_set:
  - chg: CHG-001
    file: ferramentas/tools_a2a.py
    purpose: Combinar exato e parcial em uma consulta preservando a prioridade do exato
approval:
  by: user
  at: 2026-12-02T14:35:00-03:00
reversible_via: [CHG-001.diff]
---

# Transformação — resolução do Agent Card em uma consulta

## Medição

| Métrica | Antes | Depois |
|---------|-------|--------|
| Consultas SQL no caminho parcial | 2 | 1 |
| Teste `django_assert_num_queries(1)` | falha (2) | passa (1) |
| Suíte `a2a_hub/tests/` | 65 verdes (menos o teste novo) | 66 verdes |

O tempo absoluto é dominado pela latência do banco local; a métrica que
importa e é estável é a contagem de consultas. Nenhuma mudança de saída.

## Rede de segurança

- Testes existentes de ambiguidade, isolamento por tenant, inativo e ID.
- Teste novo `test_nome_parcial_usa_uma_query` (prova a query única).
- Teste novo `test_exato_tem_prioridade_sobre_parcial` (prova a equivalência).

## Reversão

Aplicar `CHG-001.diff` em reverso.
