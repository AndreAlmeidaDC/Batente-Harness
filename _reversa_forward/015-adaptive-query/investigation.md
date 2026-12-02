# Investigation — Feature 015: Adaptive Query no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 015-adaptive-query
**Data:** 2026-12-01
**Base:** `_reversa_forward/015-adaptive-query/requirements.md`, `_reversa_forward/012-atualizacao-epochdb/investigation.md`

---

## 1. O que o EpochDB 1.14.2 oferece para adaptive query

Do changelog upstream (0.16.0):
- **Adaptive Querying Gateway**: endpoint `/adaptive_query` no coordinator gateway e shards
- **Context Window Propagation**: `context_window` exposto em `/query` e `/adaptive_query`
- **AdaptiveRouter**: roteia e executa a query usando estratégia inteligente (vetorial, grafo, BM25, híbrido)

O método `EpochDB.adaptive_query(query, k=5, context_window=0)` está disponível na classe `EpochDB` (versão 1.14.2 instalada no venv):

```python
def adaptive_query(self, query: str, k: int = 5, context_window: int = 0) -> List[Memory]:
    from epochdb.retrieval.router import AdaptiveRouter
    router = AdaptiveRouter(self, model_id=self.extraction_model)
    return router.route_and_query(query, k=k, context_window=context_window)
```

---

## 2. Arquivos a modificar

| Arquivo | Alteração esperada |
|---------|-------------------|
| `rag/services/servidor_multitenant.py` | Adicionar rota `/adaptive_query` no `processar()`; passar `query`, `k`, `context_window` para o EpochDB |
| `rag/services/cliente_epochdb.py` | Adicionar método `buscar_adaptativo()` que chama `/adaptive_query` |
| `rag/services/recuperador_epochdb.py` | (Opcional) Integrar adaptive query como estratégia de busca |
| `rag/tests/test_servidor_multitenant.py` | Adicionar testes de `/adaptive_query` com isolamento por tenant |

---

## 3. Como o `handle_route` do upstream lida com rotas

O `EpochDBRequestHandler.handle_route()` do upstream (versão 1.14.2 instalada) não tem `/adaptive_query` nativamente — o `adaptive_query()` é um método da classe `EpochDB`, não uma rota HTTP do servidor upstream. O wrapper Harness precisa expor essa rota HTTP por conta própria, despachando para `instancia.adaptive_query()`.

---

## 4. Impacto na Política de IA

A feature 015 **não altera o modelo `PoliticaIA` nem os guardrails**. Adaptive query é decisão técnica de busca, não expõe dados além do que o agente já tem acesso.

---

## 5. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| `AdaptiveRouter` requer modelo de extração próprio | Média | Médio | Verificar compatibilidade com embedder remoto B2 do Harness; manter fallback para busca vetorial direta |
| Adaptive query retorna resultado inesperado | Baixa | Médio | O agente pode recorrer à busca vetorial tradicional se o resultado não for satisfatório |

---

Gerado por /reversa-plan em 2026-12-01