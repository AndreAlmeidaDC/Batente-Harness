# Interface: MCP (Model Context Protocol)

> Identificador: `001-harness-base-mvp`
> Contrato externo consumido por ferramentas (tools-mcp).

## Objetivo

🟡 Conectar o barramento de ferramentas a servidores MCP externos (STDIO local ou SSE/HTTP remoto) e mapear as ferramentas disponíveis.

## Transportes

| Transporte | Uso | Conexão |
|------------|-----|---------|
| STDIO | Servidor local via comando (npx, uvx) | spawn de processo |
| SSE | Servidor remoto via URL | HTTP/EventSource |

## Handshake

🟡 Listagem de ferramentas via protocolo MCP (initialize → tools/list) → mapeamento para o runtime da sessão.

## Invocação

```
tools/call { name, arguments }
```

## Erros

| Situação | Tratamento |
|----------|-----------|
| Timeout de conexão | Retry com backoff; ferramenta retorna erro; sessão segue |
| Comando inválido | Teste de conexão falha com motivo claro |
| Plano restringe MCP | Mapeamento bloqueado antes da conexão |
| Saída muito grande | Truncamento via context-pipeline |

## Segurança

🟡 Conexão MCP em canal separado da sandbox; sem compartilhamento de segredos.