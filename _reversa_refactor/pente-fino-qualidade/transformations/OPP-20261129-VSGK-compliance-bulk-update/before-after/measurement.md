# Medição — compliance

| Métrica | Antes | Depois |
|---------|-------|--------|
| UPDATEs por execução (N eventos) | N | ceil(N / 500) |
| Registros e conteúdo alterados | N | N (idêntico) |

Evidência: `observabilidade/tests/test_compliance.py` verde.
