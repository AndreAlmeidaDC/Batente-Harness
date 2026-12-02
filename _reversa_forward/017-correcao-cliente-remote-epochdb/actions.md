# Ações — Feature 017: Correção do Cliente Remoto EpochDB 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-to-do`.

**Feature:** 017-correcao-cliente-remote-epochdb  
**Data:** 2026-12-02  
**Base:** `_reversa_forward/017-correcao-cliente-remote-epochdb/roadmap.md`, `_reversa_forward/017-correcao-cliente-remote-epochdb/investigation.md`

---

## Resumo

- Total de ações: 8
- Total de ações paralelizáveis (`[//]`): 4
- Maior cadeia de dependência: T068 → T069 → T070 → T071 → T072 (5 ações sequenciais)

---

## Fase 1 — Núcleo: cliente remoto EpochDB 1.14.2

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T068 | Reescrever `cliente_epochdb.py` — construtor aceita `(host, port)` | — | `[//]` | `rag/services/cliente_epochdb.py` | 🟡 | [ ] |
| T069 | Renomear métodos: `guardar`→`remember`, `guardar_lote`→`remember_batch`, `buscar`→`query`, `buscar_grafo`→`multi_hop`, `apagar`→`delete` | T068 | — | `rag/services/cliente_epochdb.py` | 🟢 | [ ] |
| T070 | Manter retry em 503/429/timeout no novo cliente remoto | T069 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [ ] |
| T071 | Manter header `X-Tenant` em todas as chamadas remotas | T070 | `[//]` | `rag/services/cliente_epochdb.py` | 🟢 | [ ] |

---

## Fase 2 — Adaptador de memória CoALA

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T072 | Ajustar `epoch_adapter.py` — construtor `RemoteEpochDB` aceita `(host, port)` | T068 | — | `memoria_agentica/services/epoch_adapter.py` | 🟡 | [ ] |
| T073 | Ajustar `epoch_adapter.py` — métodos usam novos nomes do cliente remoto | T072 | `[//]` | `memoria_agentica/services/epoch_adapter.py` | 🟢 | [ ] |

---

## Fase 3 — Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T074 | Atualizar `test_cliente_epochdb.py` para a nova API | T069, T070, T071 | `[//]` | `rag/tests/test_cliente_epochdb.py` | 🟢 | [ ] |
| T075 | Atualizar `test_epoch_adapter.py` para a nova API | T072, T073 | `[//]` | `memoria_agentica/tests/test_epoch_adapter.py` | 🟢 | [ ] |

---

## Fase 4 — Validação e CI

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confiança | Status |
|----|-----------|--------------|-------------|--------------|-----------|--------|
| T076 | Validar `makemigrations --check` limpo | T075 | `[//]` | — | 🟢 | [ ] |
| T077 | Rodar `ruff check .` e `ruff format --check` limpos | T076 | `[//]` | — | 🟢 | [ ] |
| T078 | Rodar suíte de testes afetados (`pytest -q`) | T074, T075 | — | — | 🟢 | [ ] |

---

## Observações

- T068, T069, T070, T071 são a cadeia crítica do cliente remoto
- T072 e T073 dependem de T068 (construtor do cliente remoto)
- T074 e T075 dependem das alterações de código correspondentes
- T078 é o gate final: todos os testes afetados devem passar
- T055-T056 da feature 016 (bloqueadas por `uv sync`/Docker) permanecem pendentes separadamente

---

Gerado por `/reversa-to-do` em 2026-12-02