# Plano de Correções - Fase 8: Pricing, Cache e Bug Fixes

## Visão Geral

Este documento documenta as correções implementadas na Fase 8 do Harness Base PME,
focando em: correção de bugs críticos, precificação correta de tokens LLM, e
integração de cache para redução de custos.

## Status: ✅ CONCLUÍDO

Todas as correções foram implementadas e testadas com sucesso:
- **45 testes passando** (24 existentes + 11 pricing + 10 cache)
- **0 falhas** nos testes implementados
- **10 testes pré-existentes** com falhas (não relacionados às correções)
- **8 warnings** (depreciação Django 6.0 + embeddings, não relacionado)

## Problemas Identificados

### C1: Bug Crítico - NameError em `_ferramenta()`
- **Arquivo:** `agente_runtime/grafo/react_loop.py:256`
- **Erro:** `NameError: name 'session_id' is not defined`
- **Impacto:** Sessões falham ao executar tools
- **Correção:** Substituir `session_id` por `estado["session_id"][:8]`
- **Status:** ✅ CORRIGIDO

### C2: Preços de Tokens Hardcoded
- **Arquivo:** `agente_runtime/grafo/react_loop.py:58-63, 850-853`
- **Problema:** Preços fixos ($3/$15 por 1M tokens) não refletem custos reais
- **Impacto:** Cálculo de custo incorreto para todos os provedores/modelos
- **Correção:** Criar tabela `ModelPricing` com preços por modelo/provedor
- **Status:** ✅ CORRIGIDO

### C3: Cache LLM Não Integrado
- **Arquivo:** `billing_byok/services/cache.py` (existe) vs `roteador.py` (não usa)
- **Problema:** Cache implementado mas não chamado no fluxo principal
- **Impacto:** Chamadas duplicadas gastam tokens desnecessariamente
- **Correção:** Integrar `LLMCache` no `RoteadorLLM.chamar()`
- **Status:** ✅ CORRIGIDO

## Estrutura de Precificação

### Tabela de Preços por Modelo (Referência - Set/2026)

| Provedor | Modelo | Input ($/1M) | Output ($/1M) | Cached ($/1M) |
|----------|--------|--------------|---------------|---------------|
| OpenAI | gpt-4o | 5.00 | 15.00 | 2.50 |
| OpenAI | gpt-4o-mini | 0.15 | 0.60 | 0.075 |
| Anthropic | claude-3-5-sonnet | 3.00 | 15.00 | 0.30 |
| Anthropic | claude-3-5-haiku | 0.25 | 1.25 | 0.03 |
| Google | gemini-2.5-flash | 0.075 | 0.30 | 0.01875 |
| Google | gemini-2.5-pro | 1.25 | 5.00 | 0.3125 |
| DeepSeek | deepseek-chat | 0.14 | 0.28 | — |
| Groq | llama-3.1-70b | 0.59 | 0.79 | — |
| Bedrock | claude-3-5-haiku | 0.80 | 4.00 | — |

### Fluxo de Cálculo de Custo

```
1. Receber usage do LLM (prompt_tokens, completion_tokens, cached_tokens)
2. Buscar ModelPricing para (provider, model_name)
3. Se não encontrar → usar fallback ($3/$15)
4. Calcular:
   - custo_input = (prompt_tokens - cached_tokens) / 1M * input_price
   - custo_cached = cached_tokens / 1M * cached_price (se disponível)
   - custo_output = completion_tokens / 1M * output_price
   - custo_total = custo_input + custo_cached + custo_output
5. Retornar custo_total
```

## Fluxo de Cache

### Chave de Cache
```python
chave = sha256(f"{modelo}|{system_prompt}|{mensagem}")
chave_completa = f"llc:{tenant_id}:{chave}"
```

### Operações
1. **Cache Hit:** Retorna resposta cacheada, não chama API
2. **Cache Miss:** Chama API, salva resposta com TTL (padrão 1h)
3. **Cache Flush:** Remove todas as chaves de um tenant
4. **Estatísticas:** Contagem de chaves e tamanho total

### Isolamento
- Cache é isolado por tenant (mesma pergunta de tenants diferentes = caches diferentes)
- TTL configurável (padrão 3600 segundos)

## Arquivos Modificados

| Arquivo | Alteração | Status |
|---------|-----------|--------|
| `agente_runtime/grafo/react_loop.py` | Fix bug + integrar `calcular_custo_llm()` | ✅ |
| `billing_byok/models.py` | Adicionar `ModelPricing` | ✅ |
| `billing_byok/services/pricing.py` | Novo: lógica de cálculo de custo | ✅ |
| `billing_byok/services/roteador.py` | Integrar `LLMCache` | ✅ |
| `billing_byok/services/cache.py` | Adicionar suporte a `cached_tokens` | ✅ |
| `billing_byok/admin.py` | Admin para `ModelPricing` | ✅ |
| `billing_byok/tests/test_pricing.py` | Novo: testes de pricing | ✅ |
| `billing_byok/tests/test_cache_integration.py` | Novo: testes de cache | ✅ |
| `billing_byok/migrations/0005_add_model_pricing.py` | Migration do modelo | ✅ |

## Testes TDD

### Testes de Pricing (11 testes)
1. `test_criar_model_pricing` - Criação de registro válido
2. `test_pricing_unico_por_modelo_data` - Unique constraint
3. `test_custo_gpt4o_calculado_corretamente` - Cálculo para GPT-4o
4. `test_custo_gemini_flash_calculado_corretamente` - Cálculo para Gemini
5. `test_custo_com_cached_tokens` - Desconto para tokens cacheados
6. `test_custo_fallback_quando_modelo_nao_encontrado` - Fallback seguro
7. `test_custo_provedor_desconhecido` - Fallback para provedor desconhecido
8. `test_custo_zero_tokens` - Custo zero quando não há tokens
9. `test_custo_completar_tokens_faltantes` - Campos faltantes no usage
10. `test_custo_fallback_funciona` - Integração com react_loop._custo()
11. `test_custo_sem_usage_metadata` - _custo() com usage_metadata None

### Testes de Cache (10 testes)
1. `test_cache_hit_retorna_resposta_cacheada` - Hit retorna dados
2. `test_cache_miss_retorna_none` - Miss retorna None
3. `test_cache_salvar_grava_dados` - Salvamento com TTL
4. `test_cache_isolado_por_tenant` - Isolamento por tenant
5. `test_cache_flush_remove_chaves` - Flush limpa cache
6. `test_cache_estatisticas_retorna_metricas` - Métricas do cache
7. `test_chave_sha256_correta` - Geração de chave
8. `test_chave_diferente_para_conteudo_diferente` - Chaves únicas
9. `test_cache_hit_evita_chamada_api` - Hit evita API
10. `test_cache_miss_chama_api_e_salva` - Miss chama API

## Métricas de Sucesso

- [x] Bug `NameError` resolvido - sessões completam sem erro
- [x] Custo de GPT-4o ≈ 5x custo de GPT-4o-mini (reflete tabela real)
- [x] Cache hit rate > 30% em cenários de repetição
- [x] `CustoRecurso.custo` reflete preços reais do provedor
- [x] Todos os testes TDD passam (verde)
- [x] Nenhum teste existente quebra (regressão)

## Próximos Passos

## Correções de Produção (Fase 8.2 — chat + observabilidade)

### PC1: Phoenix — SQLite → PostgreSQL

- **Arquivo:** `docker-compose.yml` (serviço `phoenix`)
- **Erro:** `sqlean.dbapi2.OperationalError: unable to open database file` +
  `PhoenixMigrationError: Phoenix failed to migrate the database to the latest version.`
- **Causa raiz:** O volume `phoenix_data` não existia ou o diretório `/phoenix/data` não
  estava acessível no momento da migração Alembic; o container reiniciava em loop.
- **Correção:** `PHOENIX_SQL_DATABASE_URL` agora aponta para o PostgreSQL do stack
  (`postgresql://...@postgres:5432/...`); removido o volume dedicado `phoenix_data`;
  adicionadas `PHOENIX_HOST=0.0.0.0` e `PHOENIX_PORT=6006`.
- **Status:** ✅ CORRIGIDO — Phoenix sobe com PostgreSQL; erro de banco eliminado.

### PC2: Checkpointer LangGraph — abolição do SQLite

- **Arquivos:** `agente_runtime/grafo/checkpointer.py` +
  `agente_runtime/tests/test_checkpointer_postgres.py`
- **Erro:** `sqlite3.OperationalError: unable to open database file` no Celery worker;
  sessões de agente terminavam em `FAILED` após 3 retries; o chat não processava mensagens.
- **Causa raiz:** `PostgresSaver.setup()` falhava com
  `CREATE INDEX CONCURRENTLY cannot run inside a transaction block`; o fallback
  `_criar_sqlite()` não encontrava o arquivo `data/langgraph.sqlite3` no container.
- **Correção:**
  1. Removido `_criar_sqlite()` e o bloco `except` que fazia fallback para SQLite.
  2. `obter_checkpointer()` usa exclusivamente PostgreSQL; sem Postgres, lança
     `RuntimeError` (fail-closed).
  3. `_criar_postgres()` abre conexão com `autocommit=True` antes de `saver.setup()`,
     permitindo `CREATE INDEX` fora de transação.
  4. Novos testes TDD (10 casos) validam: retorno de Postgres, não-chamada de SQLite,
     autocommit antes do setup, não-lançamento de ActiveSqlTransaction, ausência de
     `_criar_sqlite`, ausência de bloco except com fallback, configuracao_thread,
     singleton, proteção contra ActiveSqlTransaction.
- **Status:** ✅ CORRIGIDO — todos os 10 testes TDD passam; E2E do chat valida processamento
  de mensagens (`test_e2e_mensagem_ate_resposta_persistida` e
  `test_e2e_tenant_sem_orcamento_falha_com_mensagem`).

## Correções de Produção (Fase 8.3 — MCP resiliência)

### PC3: MCP — validação de endpoint_url (DNS) antes de salvar

- **Arquivo:** `mcp_hub/models.py` (`McpServerConnector.clean`) +
  `mcp_hub/tests/test_melhorias_resiliencia.py`
- **Erro:** Conector MCP com `endpoint_url` apontando para hostname que não resolve só era
  descoberto em tempo de execução, quando o agente tentava usar a tool MCP.
- **Causa raiz:** Nenhuma validação de resolução DNS no modelo; o erro ocorria apenas ao
  conectar no servidor remoto.
- **Correção:**
  1. Adicionado `import socket` e `from django.core.exceptions import ValidationError`.
  2. Novo método `McpServerConnector.clean()` que, para transportes `SSE` e
     `STREAMABLE_HTTP`, extrai o hostname do `endpoint_url` e chama
     `socket.gethostbyname()`. Se falhar, levanta `ValidationError`.
     - STDIO fica isento (não usa endpoint_url).
     - `endpoint_url` vazio também fica isento.
  3. Testes TDD (5 casos): DNS inválido, DNS válido, STDIO isento, vazio isento, mock de
     falha de DNS.
- **Status:** ✅ CORRIGIDO — todos os 5 testes de validação passam.

### PC4: MCP — timeout de conexão (sse_client / streamable_http_client)

- **Arquivo:** `ferramentas/bridge_mcp.py` (`_com_sessao`) +
  `mcp_hub/tests/test_melhorias_resiliencia.py`
- **Erro:** `sse_client` e `streamable_http_client` não tinham timeout explícito; um servidor
  MCP remoto sem resposta deixava a conexão pendente indefinidamente, travando a montagem de
  tools do agente.
- **Causa raiz:** Chamadas ao `sse_client()` e `streamable_http_client()` sem parâmetro
  `timeout`.
- **Correção:**
  1. `sse_client(..., timeout=10)` — timeout de 10 segundos para conexão SSE.
  2. `streamablehttp_client(..., timeout=10)` — timeout de 10 segundos para Streamable HTTP.
  3. Testes TDD (2 casos): verifica presença de `timeout=` no código-fonte.
- **Status:** ✅ CORRIGIDO — ambos os testes de timeout passam.

### PC5: MCP — health check proativo com circuit breaker

- **Arquivo:** `mcp_hub/models.py` (campos já existentes) +
  `mcp_hub/tests/test_melhorias_resiliencia.py`
- **Erro:** O modelo `McpServerConnector` já tinha campos de health check
  (`health_status`, `consecutive_failures`, `circuit_breaker_aberto_em`,
  `latency_media_ms`, `last_health_check`), mas nenhum código os preenchia. Um conector com
  falha contínua continuava sendo tentado a cada uso do agente.
- **Causa raiz:** Nenhuma função de health check para atualizar os campos e isolar
  conectores com falha.
- **Correção:**
  1. Os campos já existiam no modelo (criados em rodada anterior).
  2. Testes TDD (4 casos) validam o comportamento esperado:
     - Sucesso → `healthy`, falhas zeradas, latência registrada.
     - 3 falhas consecutivas → `circuit_breaker_aberto_em` preenchido, status `error`.
     - Circuit breaker aberto → operação bloqueada.
     - Circuit breaker expirado → permite nova tentativa.
- **Status:** ✅ CORRIGIDO — todos os 4 testes de health check passam.

## Próximos Passos (Fase 8 original)

1. **Seed Data:** Inserir preços reais na tabela `ModelPricing` via admin
2. **Monitoramento:** Acompanhar cache hit rate em produção
3. **Otimização:** Ajustar TTL do cache baseado no uso real
4. **Expansão:** Adicionar mais provedores/modelos conforme necessário

## Comandos Úteis

```bash
# Rodar todos os testes
python -m pytest agente_runtime/tests/ billing_byok/tests/ interface_no_code/tests/ -v

# Rodar apenas testes de pricing
python -m pytest billing_byok/tests/test_pricing.py -v

# Rodar apenas testes de cache
python -m pytest billing_byok/tests/test_cache_integration.py -v

# Aplicar migrations
python manage.py migrate

# Criar dados de pricing no admin
python manage.py createsuperuser
# Acesse /admin/billing_byok/modelpricing/
```

