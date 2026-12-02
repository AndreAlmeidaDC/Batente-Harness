# Regression Watch — Feature 013: Contexto Pleno (wildcard `*`/`all`) no EpochDB

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 013-contexto-pleno-wildcard
**Data:** 2026-12-01
**Âncora:** `_reversa_sdd/` (legado: `architecture.md` + `domain.md`)

---

## 1. Watch principal (regras modificadas na feature)

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W011 | `rag/services/servidor_multitenant.py`, `processar()` | Wildcard `*`/`all` aceito apenas com `verificar_contexto_pleno` | presença | `processar()` aceita `namespace=*` sem callback `verificar_contexto_pleno` |
| W012 | `rag/services/servidor_multitenant.py`, `processar()` | Wildcard cross-tenant retorna 403 | presença | Consulta com `namespace=*` de tenant A retorna dados de tenant B |
| W013 | `rag/services/servidor_multitenant.py`, `processar()` | Wildcard sem `agente_id` retorna 403 | presença | `processar()` aceita `namespace=*` sem `agente_id` válido |
| W014 | `rag/services/cliente_epochdb.py`, `buscar()` | `contexto_pleno=True` envia `namespace=*` nos filtros | presença | `buscar(contexto_pleno=True)` não inclui `namespace="*"` em `filters` |

---

## 2. Histórico de re-extrações

*Inicialmente vazio. Será preenchido pelo agente reverso quando rodar `/reversa` de novo.*

---

## 3. Arquivadas

*Inicialmente vazio.*

---

## Observações (regras 🟡/🔴, sem peso de regressão)

- O wildcard `*`/`all` agrega nomes de namespaces dentro de um mesmo tenant; não cruza a fronteira do tenant (isolamento físico por diretório preservado)
- A autorização por agente para contexto pleno é definida por callback `verificar_contexto_pleno` injetado no construtor; a implementação concreta do callback (verificação de papel/role no tenant) fica a cargo da camada de aplicação
- A Política de IA do tenant não foi alterada; o wildcard é decisão técnica de memória, não provedor LLM/tool/MCP/A2A
- T043 e T044 bloqueadas por falta de `uv sync` e Docker; validação completa de testes e smoke release pendente

---

Gerado por /reversa-coding em 2026-12-01