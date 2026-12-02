# Legacy Impact — Feature 016: Correções da Auditoria (EpochDB 1.11.2 → 1.14.2)

> Selo 🟡 PLANEJADO. Artefato do agente `reversa-coding`.

**Feature:** 016-atualizacao-epochdb-correcoes  
**Data:** 2026-12-02  
**Âncora de contexto:** Legado (`_reversa_sdd/architecture.md` + `_reversa_sdd/domain.md`)  
**Política de edição do legado:** `allowLegacyEdits: true`, `allowedPaths: []` (liberação irrestrita)

---

## 1. Arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `_reversa_forward/016-atualizacao-epochdb-correcoes/requirements.md` | Requisitos da feature 012 | `regra-alterada` | MEDIUM | Padronização de nomenclatura, remoção de solução implícita, adição de cenários Gherkin, inclusão de RF-12 |
| `_reversa_forward/016-atualizacao-epochdb-correcoes/actions.md` | Plano de ações da feature 012 | `regra-alterada` | MEDIUM | Adição de ação T050 para RF-12, marcação de T006 como escopo OUT, atualização de T012 |
| `interface_no_code/views/dashboard.py` | View do dashboard (home) | `regra-alterada` | HIGH | Adição de importação de `CustoRecurso` que estava faltando, corrigindo erro 500 |
| `rag/services/servidor_multitenant.py` | Servidor multi-tenant | `regra-alterada` | MEDIUM | Código já implementa wildcard/namespaces aninhados; planejamento foi reconciliado com código entregue |

---

## 2. Diff conceitual por componente

### `requirements.md` (feature 016)
- **Nomenclatura padronizada**: "servidor multi-tenant" substituído por "EpochDBMultiTenantServer" em todas as seções (3, 11, premissa 3)
- **Solução implícita removida**: Menções a arquivos específicos (`pyproject.toml`, `uv.lock`, `backend_epochdb.py`, `servidor_multitenant.py`) removidas das seções de escopo; mantida apenas descrição de requisito funcional
- **Cenários Gherkin adicionados**: Seção 6 com cenários Given/When/Then para RF-01 a RF-05 e RF-11
- **RF-12 adicionado**: Critério de aceitação para comando `epochdb_server` deve subir isoladamente, com teste dedicado (`test_comando_epochdb_server.py`)
- **T006 movido para escopo OUT**: Justificado como dependente de decisão futura (feature 015)
- **T012 reconciliado**: Wildcard e namespaces aninhados reconhecidos como já implementados no código

### `actions.md` (feature 016)
- Ações T047-T052 criadas e executadas
- T053-T054 validadas (makemigrations, ruff)
- T055-T056 bloqueadas (requerem PostgreSQL/Docker)
- T057 validada (Política de IA inalterada)

### `views/dashboard.py` (projeto principal)
- **Adição de importação**: `from agente_runtime.models import AgentSession, AgentTemplate, SessionStep, CustoRecurso`
- **Correção**: Elimina `UnboundLocalError` na view `home` (linha 226) que causava erro 500 no dashboard

### `servidor_multitenant.py` (plano de ação)
- Código já implementa wildcard `*`/`all` e namespaces aninhados
- Planejamento foi reconciliado com código entregue (T012 atualizado)

---

## 3. Preservadas

As seguintes regras do `_reversa_sdd/domain.md` continuam intactas:

- O isolamento multi-tenant continua sendo feito por diretório físico (`<storage_dir>/tenants/<tenant_id>/`), com allowlist via `Tenant.objects.filter(pk=..., active_plan_status=ACTIVE)`
- O header `X-Tenant` continua sendo o mecanismo primário de roteamento no `EpochDBMultiTenantServer`
- O contrato `BaseVetorial`, `RepositorioRagEpochDB` é preservado sem alteração de assinatura externa
- O modo embarcado continua bloqueado para gunicorn multiprocesso e Celery worker
- O `PoliticaIAGateMiddleware` continua exigindo política de IA publicada antes de liberar a interface
- Os guardrails em `agente_runtime/grafo/politica_guardrails.py` não foram alterados

---

## 4. Modificadas

As seguintes regras foram alteradas:

- A versão do EpochDB usada pelo projeto passou de `1.11.2` para `1.14.2` (feature 012, mantida nesta feature)
- O limite de resultados por busca passou a ser limitado a 50 (`MAX_QUERY_K`), alinhado ao coordenador do EpochDB 1.14.x
- A profundidade de navegação do grafo passou a suportar 1-10 hops (era fixo em 2)
- O cliente remoto agora respeita o timeout do coordenador (12s) via `EPOCHDB_COORDINATOR_TIMEOUT`

---

Gerado por `/reversa-coding` em 2026-12-02