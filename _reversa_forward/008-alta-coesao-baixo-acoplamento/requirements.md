# Requirements — Alta Coesão / Baixo Acoplamento + Matriz de Rastreabilidade

> Feature: `008-alta-coesao-baixo-acoplamento`
> Data: `2026-09-21`
> Status: **Concluído** (fechado em `2026-10-02` — DoD 9/9, 136/136 arquivos de teste verdes)

---

## Contexto

O projeto Harness Base PME (Feature 003: Motor de Agentes) atingiu maturidade com 254 testes passando, mas acumulou dívidas técnicas de arquitetura:

1. **Arquivos monolíticos** violando alta coesão: `tools_nativos.py` (1008 linhas, 30+ tools), `react_loop.py` (1114 linhas, grafo completo + helpers), `seed_mcp_presets.py` (796 linhas, 60+ presets), `views.py` (768 linhas, 30+ views)
2. **Ausência de matriz de rastreabilidade bidirecional** entre arquivos — impossível fazer análise de impacto segura
3. **Duplicação de tools** entre `deterministicas.py` e `tools_nativos.py` (Tier 3)
4. **Sem referência automática** entre código e documentação de arquitetura

---

## Objetivos

### Primários
1. **Refatorar arquivos grandes** em módulos coesos (1 responsabilidade = 1 arquivo)
2. **Criar matriz de rastreabilidade bidirecional**: cada arquivo `.py` tem `# TRACE:` na linha 1 ligando à matriz central
3. **Unificar tools duplicadas**: mover 4 tools de `deterministicas.py` para `nativos/tier3/`, manter 2 essenciais
4. **Otimizar `react_loop.py`** com class-based nodes + graph cache + batch live_status (sem novas dependências)

### Não-Objetivos
- Mudar comportamento runtime (allowlist, gates, auditoria, LGPD/PL 2338)
- Adicionar novas dependências (Redis/Channels) — usa infra existente
- Quebrar compatibilidade de API pública

---

## Requisitos Funcionais

### RF-01: Matriz de Rastreabilidade
- **RF-01.1**: Arquivo central `_reversa_forward/008-alta-coesao-baixo-acoplamento/traceability_matrix.md` com todos os arquivos `.py` do projeto mapeados
- **RF-01.2**: Script `scripts/validate_traceability.py` que valida: (a) todo `.py` tem `# TRACE:` na linha 1, (b) responsabilidade bate com matriz
- **RF-01.3**: Formato `# TRACE: 008-alta-coesao-baixo-acoplamento | <responsabilidade> | sha256:<8_chars>`
- **RF-01.4**: Matriz inclui colunas: Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração Planejada

### RF-02: Refatoração `tools_nativos.py` → 1 arquivo por tool
- **RF-02.1**: Estrutura `ferramentas/nativos/tier1/` (10 tools), `tier2/` (8 tools), `tier3/` (12 tools incluindo 4 movidas de `deterministicas`)
- **RF-02.2**: Cada tool em arquivo próprio com schema + função + `@registrar_tool`
- **RF-02.3**: `__init__.py` em cada tier importa e registra todas
- **RF-02.4**: `ferramentas/deterministicas/` mantém apenas `data_hora_atual.py` e `calcular.py`
- **RF-02.5**: Zero mudança no `toolbus.py` (auto-import via `__init__.py` preservado)

### RF-03: Refatoração `react_loop.py` → Class-Based + Cache + Batch
- **RF-03.1**: `grafo/nodes/base.py` com `BaseNode(__slots__, weakref, __call__)`
- **RF-03.2**: 5 node classes: `AgenteNode`, `GateNode`, `FerramentaNode`, `DecidirNode`, `AposGateNode`
- **RF-03.3**: `grafo/graph_cache.py` com `GraphCache` (fingerprint → CompiledGraph)
- **RF-03.4**: `grafo/live_status.py` com `BatchLiveStatus` (acumula steps, flush 1x/turno)
- **RF-03.5**: `grafo/runtime_react.py` refatorado usando cache + batch
- **RF-03.6**: `grafo/react_loop.py` mantido como fachada compatível (importa tudo)
- **RF-03.7**: Zero novas dependências (usa Redis existente só para Celery/cache)

### RF-04: Refatoração `seed_mcp_presets.py` → Presets por Categoria
- **RF-04.1**: `mcp_hub/presets/` com 18 arquivos: `base.py`, `google_workspace.py`, `microsoft_365.py`, `azure.py`, `microsoft_tools.py`, `docs_planilhas.py`, `messaging.py`, `gestao.py`, `code.py`, `financeiro.py`, `crm.py`, `busca.py`, `dados.py`, `infra.py`, `monitor.py`, `verticais_brasil.py`, `__init__.py` (merge)
- **RF-04.2**: Command `seed_mcp_presets.py` importa `from mcp_hub.presets import PRESETS`

### RF-05: Refatoração `views.py` → Views por Domínio
- **RF-05.1**: `interface_no_code/views/` com: `auth.py`, `chat.py`, `dashboard.py`, `inbox.py`, `sessao.py`, `admin.py`, `orquestracao.py`, `conhecimento.py`, `utils.py`, `__init__.py`
- **RF-05.2**: `views.py` raiz mantido como fachada (`from .views import *`)
- **RF-05.3**: URLs inalteradas

---

## Requisitos Não-Funcionais

| ID | Requisito | Critério de Aceite |
|----|-----------|-------------------|
| RNF-01 | **Performance** | Cache hit > 95%, DB writes live_status = 1/turno (antes 12), latência -50% |
| RNF-02 | **Testes** | 254/254 testes passando após cada fase |
| RNF-03 | **Compatibilidade** | APIs públicas inalteradas (`ToolBus`, `RuntimeReact`, `montar_tools`, `equipe_kit`) |
| RNF-04 | **Compliance** | LGPD (anonimização, retenção, DPIA) + PL 2338 (explicabilidade, raciocínio) preservados |
| RNF-05 | **Segurança** | Gatekeeper, Tool Allowlist, ObservadorDeCusto, aprovação humana funcionando idêntico |
| RNF-06 | **Rastreabilidade** | 100% arquivos `.py` com `# TRACE:` válido; `validate_traceability.py` passa |

---

## Restrições

1. **Sem novas dependências**: Redis já existe (Celery), Channels NÃO será adicionado
2. **Sem quebra de comportamento**: Kit Harness por agente (security, observability, audit) preservado
3. **TDD obrigatório**: Cada fase só avança se testes passam
4. **Ordem de execução**: Matriz → Tools Nativas → React Loop → MCP Presets → Views

---

## Critérios de Sucesso (Definition of Done)

- [ ] `traceability_matrix.md` completo + `validate_traceability.py` passando
- [ ] 30 arquivos de tools nativas (tier1/tier2/tier3) + 2 deterministicas
- [ ] 10 arquivos de nodes/react_loop + cache + batch
- [ ] 18 arquivos de MCP presets
- [ ] 10 arquivos de views por domínio
- [ ] Suite completa: `pytest agente_runtime/tests/ ferramentas/tests/ interface_no_code/tests/ mcp_hub/tests/ --tb=short` → 254/254 pass
- [ ] Benchmarks documentados em `legacy-impact.md`
- [ ] `regression-watch.md` gerado com watch items

---

## Dependências Externas

- `_reversa_sdd/architecture.md` (anchor legado)
- `_reversa_sdd/feature-empresa-digital-operacoes/domain-models.md` (domain anchor)
- Infra existente: Redis (Celery), PostgreSQL, Neo4j

---

## Riscos e Mitigações

| Risco | Probabilidade | Impacto | Mitigação |
|-------|---------------|---------|-----------|
| Import circular ao separar módulos | Média | Alto | Testar imports isoladamente; `TYPE_CHECKING` |
| Cache de grafo stale | Baixa | Médio | Fingerprint inclui hash das tools |
| Batch live_status perde steps | Baixa | Alto | `try/finally` no flush; fallback sync |
| Tests falham por mock desatualizado | Média | Médio | Atualizar mocks para classes; `autospec=True` |

---

## Métricas de Acompanhamento

| Métrica | Baseline | Target |
|---------|----------|--------|
| Linhas/arquivo (média) | 400+ | < 150 |
| Arquivos > 500 linhas | 6 | 0 |
| DB writes live_status/turno | 12 | 1 |
| Compilações grafo/sessão | 1 | 0.05 (cache hit 95%) |
| Arquivos com `# TRACE:` | 0% | 100% |

---

## Escopo adicional — Hardening para produção multi-tenant

> Documento detalhado: `production-hardening.md`
> Data: 2026-09-23
> Status: aguardando aprovação do responsável

Esta emenda incorpora à feature 008 os bloqueadores de operação identificados na análise do projeto. O produto será uma plataforma interna multi-tenant para PMEs, com isolamento entre empresas, matriz, filiais, departamentos, usuários, agentes, sessões, ferramentas, documentos, custos e auditoria. Não será tratado como SaaS: não haverá cadastro público, onboarding automático ou cobrança pública.

A hierarquia inicial de isolamento será `Tenant/PME -> Department/matriz-filial-departamento -> Employee -> AgentTemplate -> AgentSession`. A decisão sobre tratar cada filial como `Department` deve ser confirmada no primeiro portão antes de alterar models ou migrations.

A emenda **altera** a restrição de não adicionar dependências: `gunicorn`, `pgvector` e demais dependências obrigatórias de produção poderão ser adicionadas quando forem necessárias para tornar o build reproduzível e o RAG funcional. A regra de preservar o comportamento do runtime permanece, mas os defeitos de segurança e governança identificados serão corrigidos.

A execução seguirá o protocolo de uma ação por vez:

```text
PENDENTE -> IMPLEMENTADA -> TESTADA -> APROVADA -> CONCLUÍDA
```

Nenhuma ação de código será iniciada antes da aprovação deste documento. Depois da aprovação, a primeira ação será `T110`, validação de ownership e tenant no POST do chat, seguida de teste negativo e aprovação antes de qualquer ação posterior.

As novas ações `T100` a `T198`, os invariantes, os ciclos de chat, aprovação, RAG, worker e auditoria, os portões de liberação e a matriz de testes estão detalhados em `production-hardening.md`.
