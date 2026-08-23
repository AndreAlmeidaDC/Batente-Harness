# Regression-Watch: Motor de Agentes

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`

## Itens sob vigia

| # | Watch item | Verificação | Status |
|---|-----------|-------------|--------|
| W-01 | Isolamento multi-tenant mantido em todas as consultas novas (TenantModelConfig, CustoRecurso, AgentTraceEvent, DuckDB) | Teste de isolamento cross-department em cada model novo | Vigente |
| W-02 | `RoteadorLLM` continua funcional (BYOK/plataforma, Vault, custo) após a criação do `ServicoDeModelos` | Testes existentes do roteador seguem verdes | Vigente |
| W-03 | Ferramentas `file_skill_office`, `web_skill`, `comm_skill` mantêm nome e contrato após conversão para `@tool` | Testes de ferramentas seguem verdes | Vigente |
| W-04 | Aprovação humana continua congelando a sessão e retomando após decisão | Teste de HITL com interrupt | Vigente |
| W-05 | Estado de sessões antigas (state_data JSON) continua legível | Compatibilidade de leitura retroativa | Vigente |
| W-06 | Chaves nunca em claro (referências de Vault apenas) em todas as novas configurações de modelo | Inspeção de código + teste | Vigente |
| W-07 | App `rag` segue independente de `memoria` e `agente_runtime` | import ausente no código | Vigente |
| W-08 | Reversa intocado: nenhum arquivo de `.agents/skills/` ou `.claude/skills/` alterado | diff limpo nos diretórios de skills | Vigente |

## Histórico de re-extrações

(Atualizado automaticamente pelo Reversa em re-extrações. Nenhuma re-extração até a data.)