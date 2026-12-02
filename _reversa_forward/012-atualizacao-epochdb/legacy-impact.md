# Legacy Impact — Feature 012: Atualização do EpochDB 1.11.2 → 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 012-atualizacao-epochdb
**Data:** 2026-11-30
**Âncora de contexto:** Legado (`_reversa_sdd/architecture.md` + `_reversa_sdd/domain.md`)
**Política de edição do legado no momento da execução:** `allowLegacyEdits: true`, `allowedPaths: []` (liberação irrestrita, aviso dado uma vez por sessão)

---

## 1. Arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `pyproject.toml` | Dependência EpochDB | `delta-de-contrato-externo` | HIGH | Pin da versão do EpochDB alterada de `1.11.2` para `1.14.2`, introduzindo breaking changes na API pública |
| `uv.lock` | Lockfile de dependências | `delta-de-contrato-externo` | HIGH | Re-resolvido via `uv lock` para refletir `epochdb==1.14.2` e suas dependências transitórias |
| `rag/services/backend_epochdb.py` | RepositorioRagEpochDB | `regra-alterada` | MEDIUM | Adicionados parâmetros `expand_hops`, `cold_search_mode`, `context_window` ao `buscar()`; suporte a `atom_id` em `guardar_lote()` |
| `rag/services/fachada_vetorial_epochdb.py` | BaseVetorial | `regra-alterada` | MEDIUM | Adicionada constante `MAX_QUERY_K=50`; limite aplicado em `consultar_vetores()` e `consultar_vetores_escopos()` |
| `rag/services/recuperador_epochdb.py` | RecuperadorRagEpochDB | `regra-alterada` | MEDIUM | Adicionado `MAX_TOTAL_RESULTS=50`; suporte a decomposição de query via parâmetro `decompor_query` |
| `rag/services/grafo_epochdb.py` | Grafo EpochDB | `regra-alterada` | LOW | Parâmetro `saltos` limitado a 1–10; adicionada função `consultar_entity_graph()` com fallback `multi_hop` |
| `rag/services/cliente_epochdb.py` | RemoteEpochDB | `regra-alterada` | LOW | Adicionada constante `TEMPO_LIMITE_PADRAO` (10s); suporte a `EPOCHDB_COORDINATOR_TIMEOUT` via settings |
| `memoria_agentica/services/epoch_adapter.py` | EpochAdapter (CoALA) | `regra-alterada` | MEDIUM | Pin atualizado para `1.14.2`; limite de 50 aplicado em `search()` |
| `rag/tests/test_contrato_epochdb_upstream.py` | Contrato de teste upstream | `regra-nova` | MEDIUM | Adicionados testes para `entity_graph`, `adaptive_query`, novos parâmetros de `query()` e `multi_hop()` |
| `.env.example` | Configuração de ambiente | `regra-nova` | LOW | Adicionadas variáveis `COORDINATOR_QUERY_TIMEOUT`, `COORDINATOR_GRAPH_TIMEOUT`, `MAX_QUERY_K`, `SHARD_EMBED_QUEUE_LIMIT` |
| `.env.producao` | Configuração de produção | `regra-nova` | LOW | Mesmas variáveis de ambiente adicionadas |

---

## 2. Diff conceitual por componente

### `pyproject.toml` / `uv.lock`
A dependência `epochdb` saltou da `1.11.2` para a `1.14.2`. O salto de linha maior (11.x → 1.14.x) introduz breaking changes na API pública: novos parâmetros de query (`cold_search_mode`, `expand_hops`, `context_window`), `MAX_QUERY_K` default 50, `entity_graph` com profundidade 1–10 hops, métodos `adaptive_query`, e novas dependências transitórias (`gliner>=0.2.0` para zero-shot extraction, opcional).

### `rag/services/backend_epochdb.py`
O método `buscar()` agora aceita `expand_hops`, `cold_search_mode` e `context_window`, repassando-os para `EpochDB.query()`. O método `guardar_lote()` agora suporta `atom_id` nos itens de entrada (caller-supplied atom ID preservation, novo na 1.14.x).

### `rag/services/fachada_vetorial_epochdb.py`
Adicionada constante `MAX_QUERY_K=50`, alinhada ao limite do EpochDB 1.14.x. As funções `consultar_vetores()` e `consultar_vetores_escopos()` agora aplicam `min(top_k, MAX_QUERY_K)` para evitar exceder o limite do coordenador.

### `rag/services/recuperador_epochdb.py`
Adicionada constante `MAX_TOTAL_RESULTS=50`. O método `buscar()` agora limita o total de resultados a 50 e suporta decomposição de query via parâmetro `decompor_query` (divide a consulta por vírgula, " e " ou " ou " e busca cada parte separadamente).

### `rag/services/grafo_epochdb.py`
O parâmetro `saltos` das funções `consultar_entidades()`, `consultar_relacoes()` e `consultar_vizinhos()` agora é limitado a 1–10 (era fixo em 2). Adicionada função `consultar_entity_graph()` que usa o método `entity_graph()` nativo do EpochDB quando disponível, com fallback para `multi_hop` no modo remoto.

### `rag/services/cliente_epochdb.py`
Adicionada constante `TEMPO_LIMITE_PADRAO` (10s), menor que o `COORDINATOR_QUERY_TIMEOUT` (12s) do servidor. O construtor agora aceita `timeout=None` e lê `EPOCHDB_COORDINATOR_TIMEOUT` do settings Django.

### `memoria_agentica/services/epoch_adapter.py`
Mensagem de erro de import atualizada para `epochdb==1.14.2`. O método `search()` agora limita `limite` a 50 (`min(limite, 50)`).

### `rag/tests/test_contrato_epochdb_upstream.py`
Adicionados testes para `entity_graph`, `adaptive_query`, e verificação dos novos parâmetros de `query()` (`cold_search_mode`, `expand_hops`, `context_window`) e `multi_hop()` (`expand_hops`, `context_window`).

### `.env.example` / `.env.producao`
Adicionadas quatro novas variáveis de ambiente do EpochDB 1.14.x: `COORDINATOR_QUERY_TIMEOUT=12`, `COORDINATOR_GRAPH_TIMEOUT=12`, `MAX_QUERY_K=50`, `SHARD_EMBED_QUEUE_LIMIT=100000`.

---

## 3. Preservadas

As seguintes regras do `_reversa_sdd/domain.md` continuam intactas:

- O isolamento multi-tenant continua sendo feito por diretório físico (`<storage_dir>/tenants/<tenant_id>/`), com allowlist via `Tenant.objects.filter(pk=..., active_plan_status=ACTIVE)`.
- O header `X-Tenant` continua sendo o mecanismo primário de roteamento no `EpochDBMultiTenantServer`.
- O contrato `BackendRAG` (`guardar`, `guardar_lote`, `buscar`, `buscar_grafo`, `apagar`, `fechar`) é preservado sem alteração de assinatura externa.
- O modo embarcado continua bloqueado para gunicorn multiprocesso e Celery worker (`motivo_bloqueio_modo_embarcado`).
- O `PoliticaIAGateMiddleware` continua exigindo política de IA publicada antes de liberar a interface.
- Os guardrails em `agente_runtime/grafo/politica_guardrails.py` não foram alterados; o EpochDB continua sendo infraestrutura de memória, não provedor LLM/tool/MCP/A2A.

---

## 4. Modificadas

As seguintes regras do `_reversa_sdd/domain.md` foram alteradas:

- A versão do EpochDB usada pelo projeto passou de `1.11.2` para `1.14.2`, com impacto na API pública consumida pelos 4 arquivos de import direto.
- O limite de resultados por busca passou a ser limitado a 50 (`MAX_QUERY_K`), alinhado ao coordenador do EpochDB 1.14.x.
- A profundidade de navegação do grafo passou a suportar 1–10 hops (era fixo em 2).
- O cliente remoto agora respeita o timeout do coordenador (12s) via `EPOCHDB_COORDINATOR_TIMEOUT`.

---

Gerado por /reversa-coding em 2026-11-30