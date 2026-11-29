# Medição — dashboard

| Métrica | Antes | Depois |
|---------|-------|--------|
| Consultas na carga da home (4 provedores) | 35 aggregates | 1 agregação |
| Consultas com 1 provedor | 14 | 1 |
| Resultado (tokens/dia, total, máximo) | — | idêntico |

Evidência: `interface_no_code/tests/test_dashboard_agregacao.py`
(`CaptureQueriesContext`, `len(captured_queries) == 1`).
