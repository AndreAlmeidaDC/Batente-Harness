# Actions: Motor de Agentes — fundação determinística, auditável e observável

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`
> Roadmap: `_reversa_forward/003-motor-de-agentes/roadmap.md`

## Resumo

| Métrica | Valor |
|---------|-------|
| Total de ações | 90 |
| Paralelizáveis (`[//]`) | 18 |
| Maior cadeia de dependência | 9 |

## Fase 0, Fundação do harness

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T001 | Adicionar dependências: langchain, langchain-openai, langchain-anthropic, langchain-mcp-adapters, langgraph-checkpoint-postgres, duckdb, pyarrow, opentelemetry-*, a2a-sdk | - | `[//]` | `pyproject.toml` | 🟢 | `[X]` |
| T002 | Modelo `AgentSpec` (Pydantic): persona, blueprint, tools, gates, verifiers, limits, output_schema, model_config | T001 | - | `agente_runtime/especificacao/spec.py` | 🟢 | `[X]` |
| T003 | Parser de SKILL.md (frontmatter YAML no padrão Anthropic → AgentSpec) | T002 | `[//]` | `agente_runtime/especificacao/skill_parser.py` | 🟢 | `[X]` |
| T004 | Checkpointer Postgres do LangGraph (thread_id, replay, time-travel) | T001 | - | `agente_runtime/grafo/checkpointer.py` | 🟢 | `[X]` |
| T005 | Model `TenantModelConfig` (tenant, provider, model, vault_ref, is_active) + FK `AgentTemplate.model_config` | T001 | - | `billing_byok/models.py`, `agente_runtime/models.py` | 🟢 | `[X]` |
| T006 | `ServicoDeModelos`: fábrica de chat models LangChain por tenant/agente (BYOK + plataforma, Vault) | T005 | - | `billing_byok/services/modelos.py` | 🟢 | `[X]` |
| T007 | Migrar Aprovação para `interrupt()`/`Command(resume=...)` (fim do polling) | T004 | - | `agente_runtime/grafo/runtime.py`, `loop.py` | 🟢 | `[X]` |
| T008 | Event store `AgentTraceEvent` (nó, LLM, tool, gate, aprovação, verificação, custo) via hooks do grafo | T007 | - | `agente_runtime/auditoria/models.py`, `hooks.py` | 🟢 | `[X]` |
| T009 | Medição `CustoRecurso` (criação, ativação, execução: LLM/tool/MCP/API/DuckDB/sandbox/storage) | T008 | - | `billing_byok/medicao/` | 🟢 | `[X]` |
| T010 | Migrações dos novos models + admin + registros | T005, T008, T009 | `[//]` | `billing_byok/migrations/`, `agente_runtime/migrations/` | 🟢 | `[X]` |
| T011 | Testes Fase 0: spec parse, checkpointer replay, interrupt HITL, medição | T002–T010 | `[//]` | `agente_runtime/tests/`, `billing_byok/tests/` | 🟢 | `[X]` |

## Fase 1, Kits (blueprints) e ToolBus

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T012 | Blueprint `react_loop` (default) com saída estruturada Pydantic | T004, T006, T008 | - | `agente_runtime/grafos/react_loop.py` | 🟢 | `[X]` |
| T013 | Registry de blueprints + resolução `AgentSpec.blueprint → grafo compilado` | T012 | `[//]` | `agente_runtime/grafos/registry.py` | 🟢 | `[X]` |
| T014 | Blueprints `vision_loop`, `spec_loop`, `geracao_loop` (kits distintos, mesma base) | T013 | - | `agente_runtime/grafos/` | 🟡 | `[X]` |
| T015 | ToolBus LangChain: converter ferramentas existentes para `@tool` + schema Pydantic | T001 | - | `ferramentas/chain_tools.py` | 🟢 | `[X]` |
| T016 | Bridge MCP via `langchain-mcp-adapters` (STDIO/SSE) | T015 | - | `ferramentas/bridge_mcp.py` | 🟢 | `[X]` |
| T017 | Allowlist de ferramentas por agente (imposta em código) | T015 | - | `agente_runtime/especificacao/spec.py` | 🟢 | `[X]` |
| T018 | Nós determinísticos de gate de aprovação e verificação (feedback + limite de correções) | T012, T017 | - | `agente_runtime/nos/` | 🟢 | `[X]` |
| T019 | Testes Fase 1: determinismo, kit espec_loop, allowlist, verificação em loop | T012–T018 | `[//]` | `agente_runtime/tests/`, `ferramentas/tests/` | 🟢 | `[X]` |

## Fase 2, Analista de dados (DuckDB)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T020 | App `analise`: engine DuckDB embedded + configuração de sandbox | T001 | - | `analise/duckdb_engine.py`, `analise/apps.py` | 🟢 | `[X]` |
| T021 | Ingestão de uploads (CSV/Parquet/Excel via FileSkill) no DuckDB | T020 | `[//]` | `analise/ingestao.py` | 🟢 | `[X]` |
| T022 | Snapshot read-only do Postgres → Parquet com período de sync do usuário | T020 | - | `analise/snapshots.py` | 🟢 | `[X]` |
| T023 | Tool `analise_sql` (read-only, sandbox, isolamento por tenant, auditada) | T020, T021, T022 | - | `analise/ferramentas.py` | 🟢 | `[X]` |
| T024 | Skill `analista-dados` no catálogo (PRONTA, dorme até ativação; blueprint `analista_dados`) | T023 | `[//]` | `harness_base_pme/skills/analista-dados/SKILL.md` | 🟢 | `[X]` |
| T025 | Ativação do analista no ciclo de vida (provisionamento com custo) | T024 | - | `agente_runtime/vida.py` | 🟢 | `[X]` |
| T026 | Teste barato: 1 CSV + 1 snapshot + 5 queries + medição (memória/tempo, 1M linhas) | T020–T025 | `[//]` | `analise/tests/` | 🟢 | `[X]` |

## Fase 3, Observabilidade self-hosted (padrão Red Hat AgentOps)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T027 | App `observabilidade`: OTel SDK + instrumentações django/celery/httpx + exporter self-hosted (flag) | T001 | - | `observabilidade/` | 🟢 | `[X]` |
| T028 | Rastreio replayável por sessão (prompt, raciocínio, tools, resposta, duração, custo) | T008, T027 | - | `observabilidade/traco.py` | 🟢 | `[X]` |
| T029 | Guardrails de entrada/saída + identidade por agente + avaliação contínua (LLM-as-Judge) | T027 | - | `observabilidade/guardrails.py`, `observabilidade/avaliacao.py` | 🟢 | `[X]` |
| T030 | Painéis a partir do event store (custo, sessões, falhas, aprovações) | T028 | `[//]` | `observabilidade/paineis.py` | 🟡 | `[X]` |

## Fase 4, Protocolo A2A

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T031 | App `a2a/`: servidor (expor agentes), cliente, registro de AgentCards | T001, T007 | - | `a2a/` | 🟢 | `[X]` |
| T032 | Tasks/artifacts A2A mapeando sessões; OAuth2/PKCE; tenant scoping | T031 | - | `a2a/servico.py` | 🟢 | `[X]` |

## Fase 5, Skill-criadora, designer e testes

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T033 | Skill `criador-de-skills` (padrão Anthropic) integrada ao designer; compila AgentSpec + SKILL.md | T003, T002 | - | `harness_base_pme/skills/criador-de-skills/`, `interface_no_code/` | 🟡 | `[X]` |

## Fase 6, Organograma PME e biblioteca de ferramentas (decisões do usuário)

> Decisões: supervisor coordena agentes do depto; agente por nome+cargo com vínculo opcional a Employee;
> RAG em camadas tudo opt-in (empresa/departamento/agente); ToolBus real + biblioteca da empresa;
> agente é chat conversacional; automação/fluxos são modos de execução; gráficos/dashboards são tools.

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T034 | Migrações organograma: `Department.supervisor_agent`; `AgentTemplate.role`/`employee`/`modo`; `McpServerConnector.tenant` + M2M `AgentTemplate.mcp_servers`; `RagDocumento.escopo`/`tenant`/`agent_template` | - | `[//]` | `multi_tenant/migrations/`, `agente_runtime/migrations/`, `ferramentas/migrations/`, `rag/migrations/` | 🟢 | `[X]` |
| T035 | ToolBus vivo: converter `file_skill_office`/`web_skill`/`comm_skill` em `@tool` LangChain; tools `analise_sql` (DuckDB), `gerar_visualizacao`, `supervisao_departamento` | T034 | - | `ferramentas/chain_tools.py`, `ferramentas/toolbus.py` | 🟢 | `[X]` |
| T036 | Bridge MCP real via `langchain-mcp-adapters` + biblioteca da empresa (MCP com tenant) + vínculo agente↔MCP | T035 | - | `ferramentas/bridge_mcp.py`, `ferramentas/mcp.py` | 🟢 | `[X]` |
| T037 | Runtime react_loop real: `bind_tools`/ToolNode, allowlist imposta, gates, `ToolCallLog`, trace `tool`/`mcp` | T035, T036 | - | `agente_runtime/grafo/runtime.py`, `loop.py`, `agente_runtime/ferramentas.py` | 🟢 | `[X]` |
| T038 | RAG em camadas: upload por escopo (empresa/departamento/agente) + tela "Conhecimento da Empresa" + seleção de camadas na criação do agente | T034 | `[//]` | `rag/models.py`, `rag/base_vetorial.py`, `rag/servico.py`, `interface_no_code/views_conhecimento.py` | 🟢 | `[X]` |
| T039 | Retrieval em união de escopos (agente ∪ departamento ∪ empresa) com isolamento por tenant | T038 | - | `rag/recuperador.py`, `rag/servico.py` | 🟢 | `[X]` |
| T040 | Presets de departamento (RH, Marketing, Vendas/Comercial, Financeiro) + tela "ativar" | T034 | `[//]` | `interface_no_code/presets.py`, `interface_no_code/views_governanca.py` | 🟢 | `[X]` |
| T041 | UI organograma: designer com nome+cargo+vínculo Employee; tela de departamento com supervisor; nav hierárquica Empresa→Deptos→Agentes | T034, T040 | - | `interface_no_code/templates/base.html`, `designer/`, `governanca/`, `forms.py` | 🟢 | `[X]` |
| T042 | Auditoria por agente: popular `CustoRecurso.agent_template`; página `/designer/<id>/auditoria/` (trace, custos, segurança, tool calls); link no designer | T037 | - | `agente_runtime/auditoria/registro.py`, `interface_no_code/views_designer.py` | 🟢 | `[X]` |
| T043 | Modos de execução: `AgentTemplate.modo` chat\|executor + registry de blueprints real + sessão de sistema (sem humano) | T037 | - | `agente_runtime/grafo/registry.py`, `agente_runtime/models.py`, `agente_runtime/tasks.py` | 🟢 | `[X]` |
| T044 | Automação: model `Agendamento` (crontab) + Celery beat + rotinas/fluxos + tela de configuração + histórico de execuções | T043 | - | `agente_runtime/agendamento.py`, `interface_no_code/views_designer.py` | 🟡 | `[X]` |
| T045 | Testes por fase + walkthrough autenticado + docs (ui-map, design-system) + legacy-impact/regression-watch | T034–T044 | - | `interface_no_code/test_*.py`, `_reversa_sdd/ui-map.md`, `_reversa_sdd/design-system/` | 🟢 | `[X]` |

## Fase 7, Melhorias do Sistema (expansão)

> IDs T046–T068. Novas funcionalidades solicitadas pelo usuário: wizard de criação de agente, tools REST, MCP presets, skills invisíveis, provedores LLM, página de configurações.

### 7.1 — Provedores LLM expandidos (Tier 1: OpenAI-compatible)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T046 | Adicionar 8 provedores OpenAI-compatible ao `PROVIDER_CHOICES`: groq, nvidia, grok, openrouter, together, fireworks, perplexity, deepinfra (sem modelo padrão) | - | `[//]` | `billing_byok/models.py` | 🟢 | `[X]` |
| T047 | Atualizar `roteador.py`: `_base_url()` + `plan_model()` para cada novo provider | T046 | `[//]` | `billing_byok/services/roteador.py` | 🟢 | `[X]` |
| T048 | Atualizar `agente_runtime/grafo/modelo.py`: `_por_provedor()` com base_url para cada provider | T046 | `[//]` | `agente_runtime/grafo/modelo.py` | 🟢 | `[X]` |
| T049 | Migration `billing_byok` para novo PROVIDER_CHOICES | T046 | - | `billing_byok/migrations/` | 🟢 | `[X]` |
| T050 | Testes: todos os providers resolvem URL correta, default model é None, chat call funciona | T046–T049 | `[//]` | `billing_byok/tests/test_providers.py` | 🟢 | `[X]` |

### 7.2 — GovernanceLevel vinculado a Employee

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T051 | Adicionar FK `governance_level` em `Employee` (nullable) | - | - | `multi_tenant/models.py` | 🟢 | `[X]` |
| T052 | Migration `multi_tenant` para FK governance_level | T051 | - | `multi_tenant/migrations/` | 🟢 | `[X]` |
| T053 | Atualizar `EmployeeForm` com select de governance_level | T051 | - | `interface_no_code/forms.py` | 🟢 | `[X]` |
| T054 | Atualizar template `usuario_form.html` com campo governance_level | T053 | - | `interface_no_code/templates/interface_no_code/governanca/usuario_form.html` | 🟢 | `[X]` |
| T055 | Testes: Employee com governance_level, form renderiza, view salva | T051–T054 | `[//]` | `interface_no_code/tests/test_governance.py` | 🟢 | `[X]` |

### 7.3 — MCP Presets (biblioteca de MCPs populares para PME)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T056 | Model `McpPreset` (nome, categoria, transport, command, args, endpoint_url, icon, is_active) | - | - | `ferramentas/models.py` | 🟢 | `[X]` |
| T057 | Seed command `seed_mcp_presets.py`: 27 presets (Gmail, Outlook, Excel, Google Sheets, Telegram, WhatsApp, Asaas, RD Station, Pipedrive, etc.) | T056 | - | `ferramentas/management/commands/seed_mcp_presets.py` | 🟢 | `[X]` |
| T058 | View `mcp_presets`: lista presets por categoria com botão "Instalar" | T056 | - | `interface_no_code/views_mcp.py` | 🟢 | `[X]` |
| T059 | Template `mcp_presets.html`: cards por categoria com ícones e botão instalar | T058 | - | `interface_no_code/templates/interface_no_code/mcp/mcp_presets.html` | 🟢 | `[X]` |
| T060 | View `mcp_instalar_preset`: copia preset para `McpServerConnector` do departamento | T056, T058 | - | `interface_no_code/views_mcp.py` | 🟢 | `[X]` |
| T061 | Testes: presets seedados, instalação cria connector, duplicata bloqueada | T056–T060 | `[//]` | `ferramentas/tests/test_mcp_presets.py` | 🟢 | `[X]` |

### 7.4 — Tools REST via UI

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T062 | Model `RestToolConfig` (nome, descricao, method, url, headers, body_template, auth_type, response_mapping, requer_aprovacao, is_active, tenant) | - | - | `ferramentas/models.py` | 🟢 | `[X]` |
| T063 | View `tool_rest_form`: formulário CRUD para tools REST com "Testar" | T062 | - | `interface_no_code/views_tools.py` | 🟢 | `[X]` |
| T064 | Template `tool_rest_form.html`: form com campos REST + botão testar + preview resposta | T063 | - | `interface_no_code/templates/interface_no_code/designer/tool_rest_form.html` | 🟢 | `[X]` |
| T065 | Registrar tools REST no `ToolBus._REGISTRO` dinamicamente (categoria "rest") | T062 | - | `ferramentas/toolbus.py` | 🟡 | `[X]` |
| T066 | Endpoint `tool_rest_testar`: executa request real e retorna resposta (com timeout e error handling) | T062 | - | `interface_no_code/views_tools.py` | 🟢 | `[X]` |
| T067 | Testes: CRUD REST tool, registro no ToolBus, teste de conexão, validação de URL | T062–T066 | `[//]` | `ferramentas/tests/test_rest_tools.py` | 🟢 | `[X]` |

### 7.5 — Wizard de Criação de Agente (4 etapas)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T068 | JavaScript wizard no `designer.html`: 4 steps com navegacao, validacao por etapa, POST final | T051, T062 | - | `interface_no_code/templates/interface_no_code/designer/wizard_novo_agente.html` | 🟢 | `[X]` |
| T069 | Atualizar `criar_agente()` view para aceitar POST multi-step (todos os campos das 4 etapas) | T068 | - | `interface_no_code/views.py` | 🟢 | `[X]` |
| T070 | Etapa 2: checkboxes de tools (built-in + REST + MCP) e skills vinculadas | T062, T056 | - | `interface_no_code/templates/interface_no_code/designer.html` | 🟢 | `[X]` |
| T071 | Etapa 3: chat de teste split-screen com logs descritivos (usa runtime real) | T069 | - | `interface_no_code/templates/interface_no_code/designer.html`, `agente_runtime/views.py` | 🟢 | `[X]` |
| T072 | Etapa 4: selecao A2A (outros agentes do tenant) + tarefas rotineiras inline | T069 | - | `interface_no_code/templates/interface_no_code/designer.html` | 🟢 | `[X]` |
| T073 | Testes: wizard renderiza 4 etapas, POST cria agente completo, validacao funciona | T068-T072 | `[//]` | `interface_no_code/tests/test_wizard.py` | 🟢 | `[X]` |
| T073 | Testes: wizard renderiza 4 etapas, POST cria agente completo, validacao funciona | T068-T072 | `[//]` | `interface_no_code/tests/test_wizard.py` | 🟢 | `[X]` |

### 7.6 — Skills invisíveis (creator + analyzer integrados)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T074 | Modificar `skill_nova` view: abrir wizard creator (pergunta -> gera SKILL.md -> analyzer -> aprova) | - | - | `skills/views.py` | 🟢 | `[X]` |
| T075 | Template `skill_wizard.html`: wizard de 3 passos (descricao -> preview -> aprovacao) | T074 | - | `skills/templates/skills/skill_wizard.html` | 🟢 | `[X]` |
| T076 | Modificar `skill_importar`: processar .zip (SKILL.md + scripts/ + references/) + progress bar analyzer | - | - | `skills/views.py` | 🟢 | `[X]` |
| T077 | Model `SkillBundle` (skill FK, caminho, conteudo, tipo) para armazenar arquivos associados | T076 | - | `skills/models.py` | 🟢 | `[X]` |
| T078 | Migration `skills` para SkillBundle | T077 | - | `skills/migrations/` | 🟢 | `[X]` |
| T079 | Testes: wizard creator gera skill, import .zip extrai arquivos, analyzer bloqueia CRITICAL | T074-T078 | `[//]` | `skills/tests/test_skill_wizard.py` | 🟢 | `[X]` |

### 7.7 — Página de Configurações consolidada

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T080 | View `configuracoes`: pagina com tabs | T051, T046 | - | `interface_no_code/views_config.py` | 🟢 | `[X]` |
| T081 | Template `configuracoes.html`: layout com tabs | T080 | - | `interface_no_code/templates/interface_no_code/configuracoes.html` | 🟢 | `[X]` |
| T082 | Adicionar "Configuracoes" na sidebar do `base.html` | T081 | - | `interface_no_code/templates/base.html` | 🟢 | `[X]` |
| T083 | URLs: `configuracoes/`, `configuracoes/<secao>/` | T080 | - | `interface_no_code/urls.py` | 🟢 | `[X]` |
| T084 | Testes: configuracoes renderiza, tabs linkam views corretas | T080-T083 | `[//]` | `interface_no_code/tests/test_configuracoes.py` | 🟢 | `[X]` |

### 7.8 — Validação MCP + Teste de Conexão

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T085 | Função `testar_conexao(connector)` em `bridge_mcp.py`: conecta, lista tools, retorna status + tools | T036 | - | `ferramentas/bridge_mcp.py` | 🟢 | `[X]` |
| T086 | View `mcp_testar`: endpoint AJAX que testa MCP server e retorna JSON | T085 | - | `interface_no_code/views_mcp.py` | 🟢 | `[X]` |
| T087 | Botão "Testar conexão" no form de MCP e no wizard de agente (Etapa 2) | T086 | - | templates MCP + designer | 🟢 | `[X]` |
| T088 | Testes: teste de conexão retorna tools, erro tratado, timeout funciona | T085–T087 | `[//]` | `ferramentas/tests/test_mcp_validation.py` | 🟢 | `[X]` |

### 7.9 — DeepSeek Harness Plugin Bridge (planejamento)

| ID | Descrição | Dependências | Paralelismo | Arquivo alvo | Confidência | Status |
|----|-----------|--------------|-------------|--------------|-------------|--------|
| T089 | Pesquisar e documentar: como DSH plugins se conectam ao nosso harness (Cordis kernel, manifest dsh.bundle) | - | - | `_reversa_sdd/dsh-bridge.md` | 🟡 | `[X]` |
| T090 | Protótipo: adapter que importa skill/plugin DSH como `Skill` + `AgentSkill` no nosso banco | T089 | - | `skills/dsh_adapter.py` | 🟡 | `[X]` |