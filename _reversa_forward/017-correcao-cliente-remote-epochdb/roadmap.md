# Roadmap — Feature 017: Correção do Cliente Remoto EpochDB 1.14.2

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-plan`.

**Feature:** 017-correcao-cliente-remote-epochdb  
**Data:** 2026-12-02  
**Base:** `_reversa_forward/017-correcao-cliente-remote-epochdb/requirements.md`, `_reversa_sdd/sdd/02-cliente_epochdb.md`, `_reversa_sdd/sdd/07-epoch_adapter.md`

---

## 1. Visão geral

A versão `epochdb==1.14.2` (instalada na feature 012) mudou a API pública do cliente remoto `RemoteEpochDB`:
- Construtor agora aceita apenas `(host, port)` em vez de `(url, tenant_id, namespace, timeout, token, cliente, tentativas, espera)`.
- Métodos renomeados: `guardar` → `remember`, `guardar_lote` → `remember_batch`, `buscar` → `query`, `buscar_grafo` → `multi_hop`, `apagar` → `delete`.
- Parâmetro `namespace` removido da chamada remota.

Dois módulos do Harness consomem essa API antiga e quebram com `TypeError`:
- `rag/services/cliente_epochdb.py` — `RemoteEpochDB` precisa ser reescrito.
- `memoria_agentica/services/epoch_adapter.py` — `EpochAdapter` usa `RemoteEpochDB` com parâmetros antigos.

Esta feature corrige ambos os componentes para a nova API, mantendo contratos externos, isolamento multi-tenant e retry em 503/429/timeout.

---

## 2. Fases de implementação

| Fase | Objetivo | Artefatos | Critério de saída |
|------|----------|-----------|-------------------|
| **F1** | Reescrever `cliente_epochdb.py` para a nova API | `rag/services/cliente_epochdb.py` | `RemoteEpochDB.__init__` aceita `(host, port)`; métodos renomeados; retry mantido |
| **F2** | Ajustar `epoch_adapter.py` para a nova API | `memoria_agentica/services/epoch_adapter.py` | `EpochAdapter` instancia `RemoteEpochDB` e `EpochDB` corretamente |
| **F3** | Atualizar testes de cliente remoto e adaptador | `rag/tests/test_cliente_epochdb.py`, `memoria_agentica/tests/test_epoch_adapter.py` | 100% dos testes passam com API 1.14.2 |
| **F4** | Validar CI e conformidade | `ruff check`, `ruff format`, `makemigrations --check` | CI verde, sem novas migrations |

---

## 3. Impacto na Política de IA

Esta feature **não altera o modelo `PoliticaIA` nem os guardrails** em `agente_runtime/grafo/politica_guardrails.py`. O EpochDB é infraestrutura de memória, não provedor LLM/tool/MCP/A2A. A Política de IA do tenant continua com fail-closed: sem política ativa, nada externo é liberado.

---

## 4. Riscos e mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Nova API do EpochDB 1.14.2 não expõe todos os métodos antigos | Média | Alto | Manter compatibilidade através de adaptador; usar apenas métodos disponíveis (`remember`, `remember_batch`, `query`, `multi_hop`, `delete`) |
| Endpoint `/adaptive_query` não está disponível no servidor | Baixa | Médio | Não implementar adaptive query nesta feature (fora do escopo) |
| Isolamento por tenant via header `X-Tenant` não funcionará no novo cliente | Baixa | Alto | Verificar que o header é passado em todas as chamadas remotas |
| Retry em 503/429/timeout não funciona no novo cliente | Média | Médio | Implementar retry explícito no `cliente_epochdb.py` |

---

## 5. Dependências externas

- **EpochDB 1.14.2**: já instalado via `uv sync` (feature 012)
- **Docker**: serviço `epochdb` na mesma imagem do app, porta 8001 interna, rede `backend` (feature 012)
- **CI/CD**: GitHub Actions com `uv sync --frozen`, `ruff check`, `pytest`, `makemigrations --check`

---

## 6. Critérios de aceitação (DoD)

- [ ] `RemoteEpochDB.__init__` aceita apenas `(host, port)` sem `TypeError`
- [ ] `EpochAdapter` instancia `RemoteEpochDB` no modo remoto sem `TypeError`
- [ ] `EpochAdapter` instancia `EpochDB` no modo embarcado sem alterações
- [ ] Testes `test_cliente_epochdb.py` passam (100% verde)
- [ ] Testes `test_epoch_adapter.py` passam (100% verde)
- [ ] `ruff check .` e `ruff format --check` limpos nos arquivos alterados
- [ ] `makemigrations --check` limpo
- [ ] Sem regressão de isolamento por tenant/namespace

---

## 7. Cronograma sugerido

| Semana | Atividade |
|--------|-----------|
| 1 | F1-F3: reescrever cliente remoto, ajustar adaptador, atualizar testes |
| 2 | F4: validar CI, rodar suíte de testes, verificar isolamento |

---

Gerado por `/reversa-plan` em 2026-12-02