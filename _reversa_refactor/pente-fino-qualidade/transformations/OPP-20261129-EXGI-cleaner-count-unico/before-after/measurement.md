# Medição — cleaner

| Métrica | Antes | Depois |
|---------|-------|--------|
| COUNT(*) completos por chamada (C colunas) | C | 1 |
| Demais consultas por coluna | C × k | C × k (inalterado) |

Evidência: `plugin/nativos/data_scientist/tests/test_cleaner.py` verde.
