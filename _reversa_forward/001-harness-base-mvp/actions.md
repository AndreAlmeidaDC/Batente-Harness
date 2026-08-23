# Actions: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Roadmap: `_reversa_forward/001-harness-base-mvp/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 32 |
| Paralelizáveis (`[//]`) | 10 |
| Maior cadeia de dependência | 8 |

## Fase 1, Preparação

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Criar projeto Django `harness_base_pme` com settings modulares (base/dev/prod), `.env.example` e estrutura de apps | - | `[//]` | `manage.py`, `harness_base_pme/settings/` | 🟢 | `[X]` |
| T002 | Criar apps `multi_tenant`, `billing_byok`, `agente_runtime`, `contexto`, `ferramentas`, `permissoes`, `memoria`, `verificacao`, `interface_no_code` com `startapp` | T001 | `[//]` | `harness_base_pme/settings/base.py` | 🟢 | `[X]` |
| T003 | Configurar PostgreSQL, Redis/Celery, e dependências base no `requirements.txt` (django, psycopg, celery, redis, django-environ, pydantic) | T001 | `[//]` | `requirements.txt` | 🟢 | `[X]` |
| T004 | Adicionar LangGraph, MCP SDK, httpx e clientes de LLM (openai, anthropic, deepseek, ollama) às dependências | T003 | `[//]` | `requirements.txt` | 🟡 | `[X]` |

## Fase 2, Testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T005 | Configurar pytest-django com banco de testes e fábricas básicas (Tenant, Department, Employee) | T001 | `[//]` | `pytest.ini`, `conftest.py` | 🟢 | `[X]` |
| T006 | Escrever testes de isolamento multi-tenant (cross-tenant e cross-department retornam 403) | T005, T007 | - | `multi_tenant/tests/` | 🟢 | `[X]` |
| T007 | Criar models do app `multi_tenant` (Tenant, Department, Employee, GovernanceLevel) com manager de escopo e migrações | T002 | - | `multi_tenant/models.py` | 🟢 | `[X]` |

## Fase 3, Núcleo

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T008 | Criar models do app `billing_byok` (BillingPlan, Invoice) e estender Tenant com campos BYOK e FinOps | T007 | `[//]` | `billing_byok/models.py` | 🟡 | `[X]` |
| T009 | Criar service de roteamento de LLM (decide BYOK vs plataforma por tenant+plano) com adaptador por provedor | T008 | `[//]` | `billing_byok/services/roteador.py` | 🟡 | `[X]` |
| T010 | Criar adaptador de Vault (mock para dev, interface para HashiCorp) e service de guarda de chaves | T008 | `[//]` | `billing_byok/services/vault.py` | 🟡 | `[X]` |
| T011 | Criar Tenant Gatekeeper (middleware/service que bloqueia tenants não-ACTIVE no ORM) | T008 | `[//]` | `billing_byok/services/gatekeeper.py` | 🟡 | `[X]` |
| T012 | Criar models do app `agente_runtime` (AgentTemplate, AgentSession, SessionStep) | T007 | - | `agente_runtime/models.py` | 🟡 | `[X]` |
| T013 | Implementar o grafo LangGraph do loop (Perceber→Planejar→Agir→Observar) com estado persistido | T012, T009, T011 | - | `agente_runtime/grafo/` | 🟡 | `[X]` |
| T014 | Implementar Anti-Runaway Engine (detecção de loops repetitivos) | T013 | `[//]` | `agente_runtime/seguranca/anti_runaway.py` | 🟡 | `[X]` |
| T015 | Implementar watchdog de orçamento por sessão (budget_limit vs accumulated_cost) | T013 | `[//]` | `agente_runtime/seguranca/observador_custo.py` | 🟡 | `[X]` |
| T016 | Criar tasks Celery de execução de sessão com retry e persistência de estado | T013 | `[//]` | `agente_runtime/tasks.py` | 🟡 | `[X]` |
| T017 | Criar pipeline de contexto em 5 camadas por volatilidade com formatação por provedor (XML/JSON) | T012 | `[//]` | `contexto/pipeline.py` | 🟡 | `[X]` |
| T018 | Implementar compactor em escada (truncar→podar→sumarizar) | T017 | `[//]` | `contexto/compactor.py` | 🟡 | `[X]` |
| T019 | Criar registry de ferramentas built-in (FileSkill Office, WebSkill, CommSkill) com validação Pydantic | T012 | `[//]` | `ferramentas/registro.py` | 🟡 | `[X]` |
| T020 | Criar model McpServerConnector e conector MCP (STDIO/SSE) com gating por plano | T019, T008 | - | `ferramentas/mcp.py` | 🟡 | `[X]` |
| T021 | Implementar interceptador de permissões (allowlist de comandos, validação de path com resolve+is_relative_to) | T012 | `[//]` | `permissoes/interceptador.py` | 🟢 | `[X]` |
| T022 | Implementar provisionamento de sandbox (adaptador Docker + interface E2B) e destruição garantida | T021 | `[//]` | `permissoes/sandbox.py` | 🟡 | `[X]` |
| T023 | Implementar egress filtering (allowlist de domínios no proxy/network da sandbox) | T022 | `[//]` | `permissoes/filtro_saida.py` | 🟡 | `[X]` |
| T024 | Criar models de memória (EpisodicMemory, SemanticDocument, SemanticDocumentChunk) e service de Agentic RAG | T012 | `[//]` | `memoria/rag.py` | 🟡 | `[X]` |
| T025 | Criar model VerificationResult e verificadores (planilha Office, lint de código, presença de arquivo) | T021 | `[//]` | `verificacao/verificadores.py` | 🟡 | `[X]` |
| T026 | Implementar injeção de feedback de falha como novo turno de sistema com limite de 3 correções | T025, T013 | - | `verificacao/servico.py` | 🟡 | `[X]` |

## Fase 4, Integração

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T027 | Criar modelos de interface (ApprovalRequest, AgentSkill) e service do Inbox de aprovação (Aprovar/Editar/Rejeitar) | T026 | `[//]` | `interface_no_code/inbox.py` | 🟡 | `[X]` |
| T028 | Implementar fluxo de pausa/retomada do loop: sessão WAITING_FOR_APPROVAL e descongelamento via Celery | T027, T016 | - | `agente_runtime/tasks.py` | 🟡 | `[X]` |
| T029 | Criar views/templates do designer no-code que compilam o fluxo em SKILL.md | T027 | `[//]` | `interface_no_code/templates/` | 🟡 | `[X]` |
| T030 | Criar views/templates do chat de agente, Inbox de aprovação e relatório de sessão (HTMX) | T028, T029 | - | `interface_no_code/templates/` | 🟡 | `[X]` |
| T031 | Criar views/templates do Billing Hub e Painel BYOK com medidor de cotas em tempo real | T030, T009 | - | `interface_no_code/templates/` | 🟡 | `[X]` |

## Fase 5, Polimento

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T032 | Registrar auditoria de sessões, decisões e eventos de segurança; gerar relatório final por sessão | T031 | - | `permissoes/auditoria.py` | 🟡 | `[X]` |

## Notas de execução

- Nomes de funções, classes, arquivos e docstrings em pt-br (convenção do projeto).
- Cada app expõe services.py para reduzir acoplamento entre apps.
- Todo model usa manager de escopo multi-tenant.

## Emendas

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| E001 | Migrar gerenciador de pacotes de pip (`requirements.txt`) para `uv` (`pyproject.toml` + `uv.lock`) e atualizar onboarding | - | - | `pyproject.toml`, `uv.lock`, `onboarding.md` | 🟢 | `[X]` |

## Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-19 | Versão inicial gerada por `/reversa-to-do` | reversa |
| 2026-08-19 | Emenda E001: migração para uv | reversa |
