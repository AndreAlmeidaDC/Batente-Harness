# Contrato: MCP Busca Copilot

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`

## Endpoint

```
GET /mcp/?q=<mensagem_natural>
```

A view `mcp_lista` processa o parâmetro `q`. Se o conteúdo parecer linguagem natural (>10 chars, não é busca simples por nome) e LLM estiver configurado, processa como copilot.

## Request

| Campo | Tipo | Obrigatório | Descrição |
|-------|------|-------------|-----------|
| q | string | sim | Mensagem do usuário (ex: "quero conectar meu Gmail") |

## Response (HTML — renderiza preview inline)

Se copilot identifica preset:

```html
<div class="copilot-preview">
  <h3>Conector identificado: Gmail</h3>
  <p>Precisa de: Chave da API</p>
  <p>Como obter: <a href="https://console.cloud.google.com/apis/credentials">Console do Gmail API</a></p>
  <form method="post" action="/mcp/3/ativar/">
    <input type="hidden" name="copilot" value="true">
    <input type="text" name="api_key" placeholder="Cole sua chave aqui">
    <button type="submit">Ativar e salvar</button>
  </form>
</div>
```

Se copilot não identifica:

```html
<div class="copilot-fallback">
  <p>Não encontrei um conector para "{{ q }}". Tente buscar por nome.</p>
</div>
```

## Lógica de identificação

1. Se LLM não configurado → busca por nome (comportamento atual)
2. Se mensagem < 10 chars → busca por nome
3. Se mensagem contém termos de busca conhecidos (gmail, slack, etc.) → busca por nome
4. Caso contrário → envia para LLM com lista de presets disponíveis
5. LLM retorna JSON: `{"preset_id": "<uuid>", "confidence": 0.95}`
6. Se confidence < 0.7 → fallback para busca por nome
7. Se confidence >= 0.7 → renderiza preview

## Erros

| Cenário | Comportamento |
|---------|---------------|
| LLM indisponível | Fallback para busca por nome |
| LLM retorna preset inexistente | Mensagem de erro + sugestão de busca manual |
| LLM retorna campos faltantes | Preview mostra apenas campos disponíveis |

## Idempotência

Read-only (GET). Sem efeitos colaterais. Ativação requer POST separado.

## Timeout

- LLM: 5 segundos (configurável)
- Se timeout → fallback para busca por nome
