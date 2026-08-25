# Harness Base PME

> Plataforma multi-tenant de agentes no-code.

## Feature 003: Motor de Agentes

**Status:** Fase 7 em progresso (T046-T090)
**Testes:** 254/254 passando
**Migrations:** Todas aplicadas

### Apps

- `agente_runtime/` — Grafo de execucao, sessions, especificacao
- `billing_byok/` — Provedores LLM (13), BYOK, billing
- `ferramentas/` — MCP, ToolBus, RestToolConfig, MCP Presets
- `interface_no_code/` — UI no-code, designer, wizard, configuracoes
- `multi_tenant/` — Tenant, Department, Employee, GovernanceLevel
- `skills/` — Skills reutilizaveis, analyzer, creator, bundles
- `context_pipeline/` — RAG e contexto
- `memory_rag/` — Memoria e vetores
- `auditoria/` — Dashboard de auditoria, timeline, grafo, score de conformidade (LGPD + PL 2338)
- `observabilidade/` — Metricas, compliance (anonimizacao/retencao), evals, classificacao de risco

### Fase 7 — Melhorias do Sistema

| Modulo | Acoes | Status |
|--------|-------|--------|
| 7.1 LLM Providers | T046-T050 | ✅ 13 providers, 51 testes |
| 7.2 GovernanceLevel | T051-T055 | ✅ FK Employee, 11 testes |
| 7.3 MCP Presets | T056-T061 | ✅ 42 presets (incl. 3 verticais BR), 11 testes |
| 7.4 Tools REST | T062-T067 | ✅ CRUD + teste, 7 testes |
| 7.5 Wizard Agente | T068-T073 | ✅ 4 etapas, 6 testes |
| 7.6 Skills Invisiveis | T074-T079 | ✅ Wizard creator, 6 testes |
| 7.7 Configuracoes | T080-T084 | ✅ Pagina consolidada, 5 testes |

### Arquivos Principais

- `_reversa_forward/003-motor-de-agentes/actions.md` — 90 acoes
- `_reversa_sdd/sdd/` — 9 specs SDD
- `_reversa_sdd/prd.md` — PRD greenfield anchor

### Comandos Uteis

```bash
# Testes
& ".venv\Scripts\python.exe" -m pytest skills/tests/ billing_byok/tests/test_providers.py interface_no_code/tests/ ferramentas/tests/ --tb=short

# Migrations
& ".venv\Scripts\python.exe" manage.py makemigrations
& ".venv\Scripts\python.exe" manage.py migrate

# Conformidade LGPD + PL 2338 (agendar diariamente)
& ".venv\Scripts\python.exe" manage.py compliance_run

# Runserver
& ".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:8000
```

### Credenciais

- Login: `demo` / `admin123` (Super Admin)
- Tenant: "Empresa Demo" (sem chave LLM)
- Servidor: `127.0.0.1:8000`
