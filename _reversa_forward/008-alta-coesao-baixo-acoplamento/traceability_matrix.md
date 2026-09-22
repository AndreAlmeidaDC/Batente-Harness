# Matriz de Rastreabilidade — Feature 008: Alta Coesão / Baixo Acoplamento

> Identificador: `008-alta-coesao-baixo-acoplamento`
> Data: `2026-09-21`
> Total de arquivos mapeados: **156** (exceto .venv, __pycache__, migrations)

---

## Formato

| Coluna | Descrição |
|--------|-----------|
| **Arquivo** | Caminho relativo do arquivo `.py` |
| **Responsabilidade** | Descrição curta (usada no `# TRACE:`) |
| **Dependências** | Arquivos/módulos que este importa (seta →) |
| **Dependentes** | Arquivos que importam este (seta ←) |
| **Hot Path** | `SIM` se está no caminho crítico de latência |
| **Refatoração** | Fase/Ação no `actions.md` que toca este arquivo |

---

## Core do Grafo (`agente_runtime/grafo/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `react_loop.py` | Orquestração ReAct: nodes, live_status, system_prompt, auditoria | `checkpointer`, `modelo`, `roteador`, `ferramentas.toolbus`, `auditoria.registro`, `multi_tenant` | `tasks.py`, `views.py`, `streaming.py` | **SIM** | FASE 2: Fachada compatível (T029) |
| `runtime_react.py` | RuntimeReact refatorado: cache + batch + nodes | `nodes.*`, `graph_cache`, `live_status`, `system_prompt`, `auditoria` | `react_loop.py` (fachada), `tasks.py` | **SIM** | FASE 2: T028 |
| `nodes/base.py` | `BaseNode` — `__slots__`, `weakref`, `__call__` abstrato | — | `agente_node.py`, `gate_node.py`, `ferramenta_node.py`, `decidir_node.py`, `apos_gate_node.py` | Não | FASE 2: T020 |
| `nodes/agente_node.py` | `AgenteNode` — LLM + retry + live_status steps | `base.py`, `modelo`, `roteador`, `pricing` | `runtime_react.py` | **SIM** | FASE 2: T021 |
| `nodes/gate_node.py` | `GateNode` — aprovação humana via `interrupt()` | `base.py`, `multi_tenant.services`, `ferramentas.toolbus` | `runtime_react.py` | **SIM** | FASE 2: T022 |
| `nodes/ferramenta_node.py` | `FerramentaNode` — execução tools + audit | `base.py`, `ferramentas.toolbus`, `auditoria.registro` | `runtime_react.py` | **SIM** | FASE 2: T023 |
| `nodes/decidir_node.py` | `DecidirNode` — roteamento puro stateless | `base.py` | `runtime_react.py` | Não | FASE 2: T024 |
| `nodes/apos_gate_node.py` | `AposGateNode` — pós-aprovação | `base.py` | `runtime_react.py` | Não | FASE 2: T025 |
| `graph_cache.py` | `GraphCache` — fingerprint → CompiledGraph | `langgraph` | `runtime_react.py` | **SIM** | FASE 2: T026 |
| `live_status.py` | `BatchLiveStatus` — acumula steps, flush 1x/turno | `agente_runtime.models` | `runtime_react.py` | **SIM** | FASE 2: T027 |
| `checkpointer.py` | Checkpointer Django para LangGraph | `AgentSession` | `react_loop.py`, `runtime.py` | Não | Estável |
| `modelo.py` | Factory de chat models (BYOK) | `billing_byok.roteador` | `react_loop.py`, `runtime_react.py` | **SIM** | Estável |
| `registry.py` | Registry de blueprints | `especificacao.spec` | `tasks.py` | Não | Estável |
| `loop.py` | Grafo linear legado (polling-based) | `registro.py`, `verificacao` | `runtime.py` | Não | Depreciado |
| `runtime.py` | Runtime legado | `loop.py`, `checkpointer` | `tasks.py` (legacy) | Não | Depreciado |

---

## Ferramentas (`ferramentas/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `toolbus.py` | Core ToolBus: registry global, execução com allowlist, auditoria | `tools_builtin`, `tools_nativos`, `tools_deterministicas` | `ferramentas.py`, `rest_bridge.py`, `react_loop.py` | **SIM** | Estável (auto-import preservado) |
| `tools_builtin.py` | 7 tools built-in (file, web, sql, viz, supervisão) | `toolbus.registrar_tool` | `toolbus.py` (auto-import) | **SIM** | FASE 1: Mover para `builtins/` |
| `tools_nativos.py` | 30 tools nativas (3 tiers) | `toolbus.registrar_tool` | `toolbus.py` (auto-import) | **SIM** | FASE 1: Separar em tier1/2/3 (T011-T013) |
| `tools_deterministicas.py` | 6 tools determinísticas | `toolbus.registrar_tool` | `toolbus.py` (auto-import) | Baixo | FASE 1: Manter 2, mover 4 (T016-T017) |
| `ferramentas/nativos/tier1/validar_cpf_cnpj.py` | Tool: validação CPF/CNPJ algoritmo | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/formatar_cpf_cnpj.py` | Tool: formatação CPF/CNPJ | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/formatar_moeda_br.py` | Tool: formatação moeda BR | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/converter_data_br.py` | Tool: conversão data BR/ISO | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/validar_chave_nfe.py` | Tool: validação chave NF-e | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/buscar_cep.py` | Tool: consulta CEP ViaCEP | `toolbus.registrar_tool`, `httpx` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/ler_pdf.py` | Tool: extração texto PDF | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/ler_excel.py` | Tool: leitura Excel/CSV | `toolbus.registrar_tool`, `pandas` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/gerar_excel.py` | Tool: geração Excel | `toolbus.registrar_tool`, `pandas` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/converter_csv_excel.py` | Tool: conversão CSV↔Excel | `toolbus.registrar_tool`, `pandas` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier2/ler_pdf_tabelas.py` | Tool: extração tabelas PDF | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/gerar_pdf.py` | Tool: geração PDF texto | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/criar_grafico.py` | Tool: gráficos matplotlib | `toolbus.registrar_tool`, `matplotlib` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/calcular_dias_uteis.py` | Tool: dias úteis BR | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/ler_xml_nf_e.py` | Tool: parsing XML NF-e | `toolbus.registrar_tool`, `xml.etree` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/hash_texto.py` | Tool: hash MD5/SHA1/SHA256 | `toolbus.registrar_tool`, `hashlib` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/contar_tokens.py` | Tool: estimativa tokens tiktoken | `toolbus.registrar_tool`, `tiktoken` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier3/ler_docx.py` | Tool: leitura DOCX | `toolbus.registrar_tool`, `python-docx` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/gerar_docx.py` | Tool: geração DOCX | `toolbus.registrar_tool`, `python-docx` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/criar_pptx.py` | Tool: geração PPTX | `toolbus.registrar_tool`, `python-pptx` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/comprimir_pdf.py` | Tool: compressão PDF | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/juntar_pdfs.py` | Tool: merge PDFs | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/dividir_pdf.py` | Tool: split PDF | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/resumo_texto.py` | Tool: resumo extrativo | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/validar_email.py` | Tool: validação email + MX | `toolbus.registrar_tool`, `dns.resolver` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/formatar_texto.py` | Tool: formatação strings (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/nativos/tier3/contar_palavras.py` | Tool: contagem palavras/chars (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/nativos/tier3/extrair_regex.py` | Tool: extração regex (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/nativos/tier3/truncar_texto.py` | Tool: truncamento inteligente (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/deterministicas/data_hora_atual.py` | Tool: data/hora atual formatada | `toolbus.registrar_tool` | `deterministicas/__init__.py` | **SIM** | FASE 1: T017 (mantém) |
| `ferramentas/deterministicas/calcular.py` | Tool: expressão matemática segura | `toolbus.registrar_tool` | `deterministicas/__init__.py` | **SIM** | FASE 1: T017 (mantém) |
| `mcp.py` | Cliente MCP (STDIO/SSE/Streamable HTTP) | `mcp_hub.models` | `ferramentas.py`, `react_loop.py` | **SIM** | Estável |
| `rest_bridge.py` | REST tools dinâmicas | `RestToolConfig` | `ferramentas.py`, `react_loop.py` | Médio | Estável |
| `bridge_mcp.py` | Bridge MCP → LangChain tools | `mcp`, `langchain` | `ferramentas.py` | **SIM** | Estável |
| `registro.py` | Registry legado (3 tools) | — | `ferramentas.py` (legacy) | Não | Depreciado |
| `ferramentas.py` | `montar_tools()` — junta ToolBus + REST + MCP + Plugins | `toolbus`, `rest_bridge`, `bridge_mcp`, `plugin` | `react_loop.py`, `tasks.py` | **SIM** | Estável |

---

## Interface No-Code (`interface_no_code/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `views.py` | 30+ views (chat, dashboard, sessões, inbox, admin) | `agente_runtime.*`, `billing_byok.*`, `multi_tenant.*`, `ferramentas.*` | `urls.py`, templates | **SIM** | FASE 4: Fachada (T060) |
| `views/auth.py` | `registro` (onboarding) | `forms.OnboardingForm`, `auth.login` | `views.py` (fachada) | Não | FASE 4: T051 |
| `views/chat.py` | `chat_agente`, `nova_sessao`, `retry_sessao`, `encerrar_sessao`, `chat_status_ajax` | `agente_runtime.tasks`, `AgentSession`, `TenantModelConfig` | `views.py` (fachada) | **SIM** | FASE 4: T052 |
| `views/dashboard.py` | `home`, `painel_executivo` | `CustoRecurso`, `SessionStep`, `ApprovalRequest` | `views.py` (fachada) | **SIM** | FASE 4: T053 |
| `views/inbox.py` | `inbox_aprovacao`, `decidir_aprovacao` | `ExecutionRequest`, `ExecutionBroker`, `InboxDeAprovacao` | `views.py` (fachada) | **SIM** | FASE 4: T054 |
| `views/sessao.py` | `relatorio_sessao` | `AgentSession`, `SessionStep`, `TraceEvent` | `views.py` (fachada) | Médio | FASE 4: T055 |
| `views/admin.py` | `super_admin_portal` | `Tenant`, `Department`, `Employee` | `views.py` (fachada) | Baixo | FASE 4: T056 |
| `views/orquestracao.py` | `painel_orquestracao` | `AgentWorkflow`, `WorkflowAgent`, `AgentSession` | `views.py` (fachada) | Baixo | FASE 4: T057 |
| `views/conhecimento.py` | `listar_conhecimento`, `upload_conhecimento`, `melhorar_texto` | `RagDocumento`, `RoteadorLLM` | `views.py` (fachada) | Médio | FASE 4: T058 |
| `views/utils.py` | Helpers compartilhados | — | `views/*.py` | Não | FASE 4: T059 |
| `views_painel.py` | Custos e segurança dashboard | `observabilidade.metrics`, `CustoRecurso` | `urls.py` | Médio | Estável |
| `views_tools.py` | CRUD Tools REST | `RestToolConfig` | `urls.py` | Baixo | Estável |
| `views_governanca.py` | Governance levels UI | `GovernanceLevel`, `Employee` | `urls.py` | Baixo | Estável |
| `views_equipe.py` | Wizard agente/equipe | `AgentTemplate`, `skills`, `equipe_kit` | `urls.py` | Médio | Estável |
| `views_config.py` | Configurações consolidadas | Multi-app | `urls.py` | Baixo | Estável |
| `streaming.py` | SSE streaming chat | `react_loop.RuntimeReact` | `views.py` | **SIM** | Estável |
| `services/equipe_kit.py` | `aplicar_kit_harness()` — injeta tools + flags | `AgentTemplate`, `KIT_TOOLS`, `KIT_SPEC_FLAGS` | `views_equipe.py`, `views.py` | **SIM** | Preservado |

---

## Multi-Tenant (`multi_tenant/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `models.py` | Tenant, Department, Employee, GovernanceLevel | Django auth | **QUASE TODOS** | **SIM** | Estável |
| `services.py` | ExecutionBroker, PolicyRule, ResourceScope | `models.py` | `react_loop.py` (gate), `inbox.py` | **SIM** | Estável |

---

## Billing BYOK (`billing_byok/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `services/roteador.py` | Roteamento LLM, 13 providers, cache | `models.py`, `vault.py` | `react_loop.py`, `modelo.py`, `views.py` | **SIM** | Estável |
| `services/pricing.py` | Cálculo custo por ModelPricing | `models.py` | `react_loop.py` (_custo, _registrar_uso) | **SIM** | Estável |
| `services/gatekeeper.py` | Verifica tenant ativo | `models.py` | `tasks.py` (Gatekeeper) | Baixo | Simplificado |
| `services/cache.py` | Cache LLM via Redis/django-redis | `django_redis` | `roteador.py` | **SIM** | Estável |
| `services/vault.py` | Integração Vault (mock/HashiCorp) | — | `roteador.py` | Baixo | Estável |

---

## Auditoria (`auditoria/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `registro.py` | `registrar_uso_llm`, `registrar_evento`, `registrar_custo` | `models.py` | `react_loop.py` | **SIM** | Estável |
| `views.py` | Dashboard auditoria, timeline, grafo, score | `models.py`, `SessionIO` | `urls.py` | Médio | Estável |

---

## Observabilidade (`observabilidade/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `compliance.py` | LGPD + PL 2338: anonimização, exportação, retenção, DPIA | `AgentTraceEvent`, `CustoRecurso` | `management/commands/compliance_run.py` | Baixo | Estável |
| `metrics.py` | Métricas agente/modelo, custo por período | `CustoRecurso` | `views_painel.py` | Médio | Estável |
| `evals.py` | Avaliação automática agentes | — | — | Baixo | Estável |

---

## MCP Hub (`mcp_hub/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `models.py` | McpPreset, McpServerConnector | — | `presets/`, `management/commands/` | Baixo | Estável |
| `management/commands/seed_mcp_presets.py` | Seed 60+ presets | `models.py` | Deploy | Baixo | FASE 3: T044 |
| `presets/base.py` | Helpers OAuth/API key | — | `presets/*.py` | Não | FASE 3: T041 |
| `presets/google_workspace.py` | 8 presets Google | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/microsoft_365.py` | 5 presets M365 | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/azure.py` | 2 presets Azure | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/microsoft_tools.py` | 4 presets MS Tools | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/docs_planilhas.py` | 4 presets Docs | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/messaging.py` | 4 presets Messaging | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/gestao.py` | 10 presets Gestão | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/code.py` | 2 presets Code | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/financeiro.py` | 5 presets Financeiro | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/crm.py` | 5 presets CRM | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/busca.py` | 3 presets Busca | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/dados.py` | 2 presets Dados | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/infra.py` | 4 presets Infra | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/monitor.py` | 3 presets Monitor | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/verticais_brasil.py` | 3 presets BR (Fiscal, Agro, Jurídico) | `base.py` | `__init__.py` | Não | FASE 3: T042 |
| `presets/__init__.py` | `PRESETS = merge` de todos | `*.py` | `seed_mcp_presets.py` | Não | FASE 3: T043 |

---

## Skills (`skills/`)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `business.py` | Compilação + persistência skills (hierarquia empresa→depto→agente) | `especificacao.spec`, `models.py` | `views_equipe.py`, `react_loop.py` | Médio | Estável |
| `models.py` | Skill, SkillVersion, AgentSkill, Catalog | — | `business.py` | Baixo | Estável |
| `creator.py` | Wizard criação skill | — | `views_equipe.py` | Baixo | Estável |
| `analyzer.py` | Análise skill → spec | — | `creator.py` | Baixo | Estável |

---

## Scripts de Validação (Novos)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `scripts/validate_traceability.py` | Valida `# TRACE:` em todos .py | `traceability_matrix.md` | CI/CD | Não | FASE 0: T002 |

---

## Legenda

- **Hot Path = SIM**: Arquivo no caminho crítico de latência (LLM call, tool exec, live_status write, allowlist check)
- **Refatoração**: Fase/Ação no `actions.md` — "Estável" = não será alterado, "Depreciado" = legado mantido para compat
- **Dependências/Dependentes**: Setas lógicas de importação (→ importa, ← importado por)
---

## Tools Novas (Fase 1 - Refatoração)

### Tier 1 - Alto valor, baixa complexidade (10 tools)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `ferramentas/nativos/tier1/validar_cpf_cnpj.py` | Tool nativa Tier 1: validação CPF/CNPJ por algoritmo | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/formatar_cpf_cnpj.py` | Tool nativa Tier 1: formatação CPF/CNPJ padrão BR | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/formatar_moeda_br.py` | Tool nativa Tier 1: formatação moeda BR (R$ 1.234,56) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/converter_data_br.py` | Tool nativa Tier 1: conversão data BR ↔ ISO | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/validar_chave_nfe.py` | Tool nativa Tier 1: validação chave NF-e módulo 11 | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/buscar_cep.py` | Tool nativa Tier 1: consulta CEP ViaCEP | `toolbus.registrar_tool`, `httpx` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/ler_pdf.py` | Tool nativa Tier 1: extração texto PDF com seleção páginas | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/ler_excel.py` | Tool nativa Tier 1: leitura Excel/CSV estruturada | `toolbus.registrar_tool`, `pandas` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/gerar_excel.py` | Tool nativa Tier 1: geração Excel a partir de registros | `toolbus.registrar_tool`, `pandas` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |
| `ferramentas/nativos/tier1/converter_csv_excel.py` | Tool nativa Tier 1: conversão CSV ↔ Excel | `toolbus.registrar_tool`, `pandas` | `nativos/__init__.py` | **SIM** | FASE 1: T011 |

### Tier 2 - Alto valor, média complexidade (8 tools)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `ferramentas/nativos/tier2/ler_pdf_tabelas.py` | Tool nativa Tier 2: extração tabelas PDF estruturadas | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/gerar_pdf.py` | Tool nativa Tier 2: geração PDF a partir de texto | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/criar_grafico.py` | Tool nativa Tier 2: gráficos matplotlib (barras, pizza, linha, dispersão) | `toolbus.registrar_tool`, `matplotlib` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/calcular_dias_uteis.py` | Tool nativa Tier 2: cálculo dias úteis com feriados BR | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/ler_xml_nf_e.py` | Tool nativa Tier 2: parsing XML NF-e campos principais | `toolbus.registrar_tool`, `xml.etree` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/hash_texto.py` | Tool nativa Tier 2: hash MD5/SHA1/SHA256 de texto | `toolbus.registrar_tool`, `hashlib` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |
| `ferramentas/nativos/tier2/contar_tokens.py` | Tool nativa Tier 2: estimativa tokens para gestão contexto LLM | `toolbus.registrar_tool`, `tiktoken` | `nativos/__init__.py` | **SIM** | FASE 1: T012 |

### Tier 3 - Valor médio, complexidade variada (12 tools)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `ferramentas/nativos/tier3/ler_docx.py` | Tool nativa Tier 3: extração texto Word (.docx) | `toolbus.registrar_tool`, `python-docx` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/gerar_docx.py` | Tool nativa Tier 3: geração Word (.docx) a partir de texto | `toolbus.registrar_tool`, `python-docx` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/criar_pptx.py` | Tool nativa Tier 3: geração PowerPoint (.pptx) | `toolbus.registrar_tool`, `python-pptx` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/comprimir_pdf.py` | Tool nativa Tier 3: compressão PDF remove imagens | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/juntar_pdfs.py` | Tool nativa Tier 3: merge múltiplos PDFs | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/dividir_pdf.py` | Tool nativa Tier 3: split PDF extrai páginas específicas | `toolbus.registrar_tool`, `pymupdf` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/resumo_texto.py` | Tool nativa Tier 3: resumo extrativo por frequência | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/validar_email.py` | Tool nativa Tier 3: validação email + verificação MX | `toolbus.registrar_tool`, `dns.resolver` | `nativos/__init__.py` | **SIM** | FASE 1: T013 |
| `ferramentas/nativos/tier3/formatar_texto.py` | Tool nativa Tier 3: formatação strings (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/nativos/tier3/contar_palavras.py` | Tool nativa Tier 3: contagem palavras/chars/linhas (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/nativos/tier3/extrair_regex.py` | Tool nativa Tier 3: extração regex (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |
| `ferramentas/nativos/tier3/truncar_texto.py` | Tool nativa Tier 3: truncamento inteligente (movida de deterministicas) | `toolbus.registrar_tool` | `nativos/__init__.py` | **SIM** | FASE 1: T013, T016 |

### Builtins - 7 tools HARNESS_TOOLS (SEMPRE ativas)

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `ferramentas/builtins/file_skill_office.py` | Tool built-in: file_skill_office - sandbox files | `toolbus.registrar_tool`, `django.conf.settings` | `builtins/__init__.py` | **SIM** | FASE 1: T019 |
| `ferramentas/builtins/web_skill.py` | Tool built-in: web_skill - HTTP com allowlist | `toolbus.registrar_tool`, `permissoes.filtro_saida`, `httpx` | `builtins/__init__.py` | **SIM** | FASE 1: T019 |
| `ferramentas/builtins/comm_skill.py` | Tool built-in: comm_skill - comunicados mutáveis | `toolbus.registrar_tool` | `builtins/__init__.py` | **SIM** | FASE 1: T019 |
| `ferramentas/builtins/analise_sql.py` | Tool built-in: analise_sql - DuckDB read-only | `toolbus.registrar_tool`, `ferramentas.duckdb_engine` | `builtins/__init__.py` | **SIM** | FASE 1: T019 |
| `ferramentas/builtins/gerar_visualizacao.py` | Tool built-in: gerar_visualizacao - gráficos SVG/HTML | `toolbus.registrar_tool`, `ferramentas.visualizacao` | `builtins/__init__.py` | **SIM** | FASE 1: T019 |
| `ferramentas/builtins/supervisao_departamento.py` | Tool built-in: supervisao_departamento - métricas operacionais | `toolbus.registrar_tool`, `ferramentas.supervisao` | `builtins/__init__.py` | **SIM** | FASE 1: T019 |

### __init__.py dos Tiers e Builtins

| Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração |
|---------|------------------|--------------|-------------|----------|-------------|
| `ferramentas/nativos/tier1/__init__.py` | Tools nativas Tier 1: alto valor, baixa complexidade (10 tools) | 10 tools | `nativos/__init__.py` | Não | FASE 1: T014 |
| `ferramentas/nativos/tier2/__init__.py` | Tools nativas Tier 2: alto valor, média complexidade (8 tools) | 8 tools | `nativos/__init__.py` | Não | FASE 1: T014 |
| `ferramentas/nativos/tier3/__init__.py` | Tools nativas Tier 3: valor médio, complexidade variada (12 tools) | 12 tools | `nativos/__init__.py` | Não | FASE 1: T014 |
| `ferramentas/nativos/__init__.py` | Tools nativas: agrega Tier 1, 2 e 3 (30 tools) | `tier1`, `tier2`, `tier3` | `toolbus.py` (auto-import) | Não | FASE 1: T015 |
| `ferramentas/builtins/__init__.py` | Tools built-in: 7 tools infraestrutura (HARNESS_TOOLS) | 7 tools | `toolbus.py` (auto-import) | Não | FASE 1: T019 |

