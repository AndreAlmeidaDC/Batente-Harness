# Regression Watch — Feature 015: Adaptive Query no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 015-adaptive-query
**Data:** 2026-12-01
**Âncora:** `_reversa_sdd/` (legado: `architecture.md` + `domain.md`)

---

## 1. Watch principal (regras modificadas na feature)

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W018 | `rag/services/servidor_multitenant.py`, `processar()` | Rota `/adaptive_query` chama `instancia.adaptive_query()` | presença | `processar()` não trata `/adaptive_query` |
| W019 | `rag/services/cliente_epochdb.py`, `buscar_adaptativo()` | Chama POST `/adaptive_query` com `query`, `k`, `context_window` | presença | `buscar_adaptativo()` não envia `query` para `/adaptive_query` |
| W020 | `rag/services/recuperador_epochdb.py` | Adaptive query disponível como estratégia opcional | presença | `recuperador_epochdb.py` não referencia `adaptive_query` |

---

## 2. Histórico de re-extrações

*Inicialmente vazio. Será preenchido pelo agente reverso quando rodar `/reversa` de novo.*

---

## 3. Arquivadas

*Inicialmente vazio.*

---

## Observações (regras 🟡/🔴, sem peso de regressão)

- O `AdaptiveRouter` do EpochDB 1.14.2 pode requerer modelo de extração próprio; verificar compatibilidade com embedder remoto B2 do Harness
- T066–T071 bloqueadas por falta de `uv sync` e Docker; validação completa de testes e smoke release pendente
- A Política de IA do tenant não foi alterada; adaptive query não expõe dados além do acesso do agente

---

Gerado por /reversa-coding em 2026-12-01