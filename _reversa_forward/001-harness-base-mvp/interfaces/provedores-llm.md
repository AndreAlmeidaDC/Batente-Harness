# Interface: Provedores de LLM

> Identificador: `001-harness-base-mvp`
> Contrato externo consumido pelo roteador de LLM (billing_byok → agente_runtime).

## Objetivo

🟡 Enviar chamadas de chat/completions ao provedor ativo (plataforma ou BYOK) com formato e autenticação adequados.

## Provedores suportados

| Provedor | Formato | Autenticação | Notas |
|----------|---------|--------------|-------|
| OpenAI | Chat Completions (JSON roles) | Bearer token | |
| Anthropic | Messages (XML/JSON, headers x-api-key) | x-api-key | |
| DeepSeek | OpenAI-compatible | Bearer token | |
| Azure OpenAI | OpenAI-compatible com endpoint custom | api-key header | byok_api_base_url |
| Ollama | OpenAI-compatible local | sem chave | byok_api_base_url |

## Request (abstraído pelo roteador)

```
POST <base_url>/<chat_path>
Headers: Authorization/Bearer ou x-api-key
Body: { model, messages, max_tokens, ... }
```

## Response

```
{ content, usage: { prompt_tokens, completion_tokens, total_tokens }, cost }
```

## Erros

| Código | Tratamento |
|--------|-----------|
| 401 | Chave inválida → fallback p/ plataforma (se plano permite) ou pausa com aviso |
| 429 / rate limit | Retry com backoff (máx 2) |
| Timeout | Retry com backoff; senão FAILED |
| 5xx | Retry; senão erro claro ao runtime |

## Idempotência

🟡 Não aplicável (chamadas stateless). Custo calculado no retorno e debitado na sessão/tenant.