# Regression Watch: MCP Hub

> Identificador: `004-mcp-hub`
> Data: `2026-08-22`

## Testes de Regressao

### Testes que DEVEM continuar passando

| Suite | Arquivo | Motivo |
|-------|---------|--------|
| `ferramentas/tests/test_toolbus.py` | ToolBus nao e afetado | Ferramentas built-in intactas |
| `ferramentas/tests/test_rest_tools.py` | REST tools nao sao afetadas | `RestToolConfig` continua em `ferramentas/` |
| `ferramentas/tests/test_bridge_mcp.py` | Bridge MCP muda import | Deve passar apos atualizar import |
| `interface_no_code/tests/test_gestao.py` | Gestao usa MCP | Deve passar apos atualizar import |
| `skills/tests/` | Skills nao sao afetadas | Fora de escopo |
| `billing_byok/tests/test_providers.py` | Providers nao sao afetados | Fora de escopo |

### Cenarios Criticos para Teste Manual

| Cenario | Passos | Resultado Esperado |
|---------|--------|-------------------|
| Instalar preset sem API key | Clicar "Instalar" no Gmail → deve instalar direto | `McpServerConnector` criado |
| Instalar preset com API key | Clicar "Ativar" no WhatsApp → formulario → preencher → submeter | Connector criado + credencial no Vault |
| Testar conexao | Apos instalar, clicar "Testar" | Badge muda para verde/vermelho |
| Toggle on/off | Clicar toggle na lista | `is_active` muda, config preservada |
| Criar agente com MCP | Wizard → etapa 3 → selecionar MCP | MCP vinculado ao agente |
| Executar agente com MCP | Chat → agente usa MCP tool | Tool chamada com sucesso |

### Integradors que Validam

| Integrador | O que valida |
|------------|-------------|
| `ferramentas/tests/test_bridge_mcp.py` | Bridge MCP→LangChain funciona |
| `interface_no_code/tests/test_gestao.py` | Gestao de departamentos + MCP funciona |
| `mcp_hub/tests/test_views.py` | Todas as novas views funcionam |
| `mcp_hub/tests/test_credentials.py` | Vault integration funciona |

## After-Action Checklist

Apos implementacao, verificar:

- [ ] `pytest mcp_hub/tests/` — todos os testes novos passando
- [ ] `pytest ferramentas/tests/` — testes existentes passando
- [ ] `pytest interface_no_code/tests/` — testes existentes passando
- [ ] Manually: `/mcp/` lista presets corretamente
- [ ] Manually: Ativar preset com API key → formulario limpo
- [ ] Manually: Testar conexao → resultado exibido
- [ ] Manually: Toggle on/off → funciona
- [ ] Manually: Criar agente → MCP listado na etapa 3
- [ ] Manually: Executar agente → MCP tool chamada
