# Regression Watch — Feature 016: Correções da Auditoria (EpochDB 1.11.2 → 1.14.2)

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 016-atualizacao-epochdb-correcoes  
**Data:** 2026-12-02  
**Âncora:** `_reversa_sdd/` (legado: `architecture.md` + `domain.md`)

---

## 1. Watch principal (regras modificadas na feature)

| ID | Origem (arquivo, seção) | Regra esperada após mudança | Tipo de verificação | Sinal de violação |
|----|-------------------------|-----------------------------|---------------------|-------------------|
| W018 | `rag/services/servidor_multitenant.py`, `processar()` | Wildcard `*`/`all` aceito apenas com `verificar_contexto_pleno` | presença | `processar()` aceita `namespace=*` sem callback `verificar_contexto_pleno` |
| W019 | `rag/services/servidor_multitenant.py`, `processar()` | Wildcard cross-tenant retorna 403 | presença | Consulta com `namespace=*` de tenant A retorna dados de tenant B |
| W020 | `rag/services/cliente_epochdb.py`, `buscar()` | `contexto_pleno=True` envia `namespace=*` nos filtros | presença | `buscar(contexto_pleno=True)` não inclui `namespace="*"` em `filters` |
| W021 | `interface_no_code/views/dashboard.py`, `home()` view | Importação de `CustoRecurso` no escopo do módulo | presença | `CustoRecurso` usado sem importação no nível do módulo |
| W022 | `interface_no_code/views/dashboard.py`, `home()` view | View `home` retorna 200 para usuário autenticado | presença | View `home` retorna 500 (Internal Server Error) |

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
- A Política de IA do tenant não foi alterada; wildcard e namespaces aninhados são decisão técnica de memória, não provedor LLM/tool/MCP/A2A
- T055 (testes completos) e T056 (smoke release) bloqueadas por falta de `uv sync` e Docker; validação completa pendente

---

Gerado por `/reversa-coding` em 2026-12-02