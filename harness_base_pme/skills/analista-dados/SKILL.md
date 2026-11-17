# Skill: analista-dados

> Feature: `003-motor-de-agentes` (Fase 2, T024)
> Status: PRONTA, dorme ate ativacao
> Blueprint: `analista_dados`

## Descricao

Skill de analise de dados que consulta o DuckDB embedded via `analise_sql`.
Fornece capacidade de responder perguntas analiticas sobre dados carregados
no tenant, com isolamento por tenant e auditoria.

## Capacidades

- Consultas SQL read-only sobre tabelas ingeridas (CSV/Parquet/Excel)
- Isolamento por tenant (filtro obrigatório de `tenant_id`)
- Auditoria de cada consulta executada

## Uso

O agente invoca a tool `analise_sql` com tenant_id e consulta SQL.
O resultado e retornado como lista de dicionarios para formatacao na resposta.

## Seguranca

- Apenas SELECT permitido (read-only)
- Nenhuma escrita no banco
- Isolamento por tenant respeitado pelo caller
