# Medição — gate de política

| Métrica | Antes | Depois |
|---------|-------|--------|
| Consultas EXISTS por turno (injeção + 2 armazenamentos) | 3 | 1 |
| Chamadas seguintes na mesma instância | 1 query cada | 0 |

Evidência: `memoria_agentica/tests/test_gate_politica_ia.py`
(`assertNumQueries(1)` em duas chamadas).
