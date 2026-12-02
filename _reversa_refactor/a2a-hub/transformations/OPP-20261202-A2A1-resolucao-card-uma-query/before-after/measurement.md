# Medição — OPP-20261202-A2A1

## Ferramenta

`django_assert_num_queries` sobre `_resolver_card("Credito", tenant.id)` com
um card chamado "Agente Credito" (o nome procurado não é exato).

## Antes

```
E   Failed: Expected 1 queries, but 2 were executed
FAILED a2a_hub/tests/test_tool_a2a.py::TestResolucaoDoCard::test_nome_parcial_usa_uma_query
```

## Depois

```
13 passed in 2.58s
```

## Conclusão

A resolução por nome caiu de 2 para 1 consulta. A prioridade do match
exato continua provada por `test_exato_tem_prioridade_sobre_parcial`.
