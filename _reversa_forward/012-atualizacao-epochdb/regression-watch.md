# Regression Watch — Feature 012: Atualização do EpochDB 1.11.2 → 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 012-atualizacao-epochdb
**Data:** 2026-11-30
**Âncora:** `_reversa_sdd/` (legado: `architecture.md` + `domain.md`)

---

## 1. Watch principal (regras modificadas na feature)

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W001 | `pyproject.toml`, dependências | `epochdb==1.14.2` (não `1.11.2`) | presença | Linha contém `epochdb==1.11.2` ou versão diferente de `1.14.2` |
| W002 | `uv.lock`, dependências | Lock resolvido para `epochdb v1.14.2` | presença | `uv lock --check` falha ou lock aponta para versão diferente |
| W003 | `rag/services/fachada_vetorial_epochdb.py`, `consultar_vetores()` | `top_k` limitado a `MAX_QUERY_K=50` | presença | Chamada a `repo.buscar()` com `limite > 50` sem `min(limite, MAX_QUERY_K)` |
| W004 | `rag/services/fachada_vetorial_epochdb.py`, `consultar_vetores_escopos()` | Limite por camada respeita `MAX_QUERY_K=50` | presença | `repo.buscar()` chamado com `limite=top_k` sem `min(top_k, MAX_QUERY_K)` |
| W005 | `rag/services/recuperador_epochdb.py`, `buscar()` | Total de resultados limitado a `MAX_TOTAL_RESULTS=50` | presença | `limite` não limitado por `min(limite, MAX_TOTAL_RESULTS)` |
| W006 | `rag/services/grafo_epochdb.py`, `_consultar_grafo()` | `saltos` limitado a 1–10 | presença | `buscar_grafo()` chamado com `saltos < 1` ou `saltos > 10` |
| W007 | `rag/services/grafo_epochdb.py`, `consultar_entity_graph()` | Função existe e aceita `profundidade` 1–10 | presença | `consultar_entity_graph` ausente ou `depth` fora de 1–10 |
| W008 | `memoria_agentica/services/epoch_adapter.py`, `search()` | `limite` limitado a 50 | presença | `self._db.query()` chamado com `k=limite` sem `min(limite, 50)` |
| W009 | `rag/services/cliente_epochdb.py`, `RemoteEpochDB.__init__()` | Timeout padrão ≤ 10s (menor que `COORDINATOR_QUERY_TIMEOUT=12s`) | presença | `timeout` padrão > 12s ou ausência de `TEMPO_LIMITE_PADRAO` |
| W010 | `rag/tests/test_contrato_epochdb_upstream.py` | Testes cobrem `entity_graph`, `adaptive_query`, novos parâmetros | presença | Testes ausentes para `entity_graph`, `adaptive_query`, `cold_search_mode`, `expand_hops`, `context_window` |

---

## 2. Histórico de re-extrações

*Inicialmente vazio. Será preenchido pelo agente reverso quando rodar `/reversa` de novo.*

---

## 3. Arquivadas

*Inicialmente vazio.*

---

## Observações (regras 🟡/🔴, sem peso de regressão)

- Wildcard `*`/`all` e namespaces aninhados (`tenant/dealer-group/dealer/store`) não foram implementados nesta feature; são decisões técnicas de memória para as features 013/014.
- Adaptive Query (`/adaptive_query`) não foi exposto pelo `EpochDBMultiTenantServer`; é decisão técnica para a feature 015.
- A Política de IA do tenant não foi alterada; o EpochDB continua sendo infraestrutura de memória, não provedor LLM/tool/MCP/A2A.
- O formato de armazenamento em disco (hot/cold tier) pode não ser retrocompatível entre 11.x e 1.14.x; snapshot do `epochdb_data` recomendado antes do upgrade em produção (T018).

---

Gerado por /reversa-coding em 2026-11-30