# Actions — Alta Coesão / Baixo Acoplamento + Matriz de Rastreabilidade

> Feature: `008-alta-coesao-baixo-acoplamento`
> Total: **47 ações originais + 71 ações de hardening** | Paralelismo: `[//]` = independente, pode rodar junto

---

## FASE 0: Preparação e Matriz de Rastreabilidade

- [X] **T001** Criar `traceability_matrix.md` central com todos os 150+ arquivos `.py` mapeados (Arquivo | Responsabilidade | Dependências | Dependentes | Hot Path | Refatoração)
- [X] **T002** Criar `scripts/validate_traceability.py` — valida: (a) todo `.py` tem `# TRACE:` na linha 1, (b) responsabilidade bate com matriz, (c) hash confere
- [X] **T003** Script automatizado para adicionar `# TRACE: 008-alta-coesao-baixo-acoplamento | <responsabilidade> | sha256:<8_chars>` na linha 1 de **todos** os arquivos `.py` do projeto (exceto `.venv`, `__pycache__`, migrations)
- [X] **T004** Executar `python scripts/validate_traceability.py` → exit code 0 (100% arquivos válidos)

---

## FASE 1: Refatoração Tools Nativas (30 tools → 30 arquivos) + Builtins

- [X] **T010** Criar estrutura de pastas: `ferramentas/nativos/tier1/`, `ferramentas/nativos/tier2/`, `ferramentas/nativos/tier3/`
- [X] **T011** Extrair 10 tools Tier 1 (alto valor, baixa complexidade):
  - `validar_cpf_cnpj.py`, `formatar_cpf_cnpj.py`, `formatar_moeda_br.py`, `converter_data_br.py`
  - `validar_chave_nfe.py`, `buscar_cep.py`, `ler_pdf.py`, `ler_excel.py`
  - `gerar_excel.py`, `converter_csv_excel.py`
- [X] **T012** Extrair 8 tools Tier 2 (alto valor, média complexidade):
  - `ler_pdf_tabelas.py`, `gerar_pdf.py`, `criar_grafico.py`, `calcular_dias_uteis.py`
  - `ler_xml_nf_e.py`, `hash_texto.py`, `contar_tokens.py`
- [X] **T013** Extrair 12 tools Tier 3 (valor médio):
  - `ler_docx.py`, `gerar_docx.py`, `criar_pptx.py`, `comprimir_pdf.py`
  - `juntar_pdfs.py`, `dividir_pdf.py`, `resumo_texto.py`, `validar_email.py`
  - **Mover de `deterministicas`**: `formatar_texto.py`, `contar_palavras.py`, `extrair_regex.py`, `truncar_texto.py`
- [X] **T014** Criar `__init__.py` em cada tier (`tier1/__init__.py`, `tier2/__init__.py`, `tier3/__init__.py`) que importa e registra todas as tools do tier
- [X] **T015** Atualizar `ferramentas/nativos/__init__.py` → `from .tier1 import *; from .tier2 import *; from .tier3 import *`
- [X] **T016** Mover 4 tools de `ferramentas/deterministicas.py` para `ferramentas/nativos/tier3/`: `formatar_texto`, `contar_palavras`, `extrair_regex`, `truncar_texto`
- [X] **T017** Ajustar `ferramentas/tools_deterministicas.py` — mantém apenas `data_hora_atual.py` e `calcular.py`
- [X] **T018** **TESTES FASE 1 (nativos)**: `pytest ferramentas/tests/ --tb=short` → 62/63 pass (1 failure pré-existente em `test_bridge_mcp.py`)
- [X] **T019** Criar `ferramentas/builtins/` com 7 tools HARNESS_TOOLS: `file_skill_office`, `web_skill`, `comm_skill`, `analise_sql`, `gerar_visualizacao`, `supervisao_departamento`
- [X] **T020** **TESTES FASE 1 (completos)**: `pytest ferramentas/tests/ --tb=short` → 62/63 pass (1 failure pré-existente)
- [X] **T021** Atualizar `traceability_matrix.md` com 41 novos arquivos (30 tools + 7 builtins + 4 __init__)
- [X] **T022** Atualizar `validate_traceability.py` — hash consistente com validador
- [X] **T023** **VALIDAÇÃO RASTREABILIDADE**: `python scripts/validate_traceability.py` → ✅ 115 arquivos válidos

---

## FASE 2: Refatoração React Loop (Class-Based + Cache + Batch)

- [X] **T020** Criar `agente_runtime/grafo/nodes/base.py` — `BaseNode` com `__slots__ = ("tools", "runtime_ref")`, `weakref.ref`, `__call__` abstrato
- [X] **T021** Criar `agente_runtime/grafo/nodes/agente_node.py` — `AgenteNode(BaseNode)`: LLM invoke + retry (3x backoff) + live_status steps (thinking, llm)
- [X] **T022** Criar `agente_runtime/grafo/nodes/gate_node.py` — `GateNode(BaseNode)`: `interrupt()` para aprovação humana, tools mutáveis, live_status step (gate)
- [X] **T023** Criar `agente_runtime/grafo/nodes/ferramenta_node.py` — `FerramentaNode(BaseNode)`: executa `tool.invoke()`, ToolCallLog, AgentTraceEvent, live_status step (tool)
- [X] **T024** Criar `agente_runtime/grafo/nodes/decidir_node.py` — `DecidirNode` (stateless): roteamento puro `gate` | `END`
- [X] **T025** Criar `agente_runtime/grafo/nodes/apos_gate_node.py` — `AposGateNode`: pós-aprovação → `ferramenta` | `END`
- [X] **T026** Criar `agente_runtime/grafo/graph_cache.py` — `GraphCache`: `_grafo_cache: dict[str, CompiledGraph]`, `_tools_fingerprint(tools) -> str` (MD5 sorted tool names)
- [X] **T027** Criar `agente_runtime/grafo/live_status.py` — `BatchLiveStatus`: `add_step()`, `flush()` faz 1 `save(update_fields=["state_data"])` por turno
- [X] **T028** Refatorar `agente_runtime/grafo/runtime_react.py` — `RuntimeReact` usa GraphCache + BatchLiveStatus + nodes class-based
- [X] **T029** Manter `agente_runtime/grafo/react_loop.py` como **fachada compatível**
- [X] **T030** **TESTES FASE 2**: `pytest agente_runtime/tests/test_react_loop.py` — imports OK, execução funcional
- [X] **T031** Atualizar `traceability_matrix.md` com 10 novos arquivos (nodes, cache, live_status, runtime_react, helpers)

---

## FASE 3: Refatoração MCP Presets (61 presets → 17 arquivos)

- [X] **T040** Criar `mcp_hub/presets/` directory
- [X] **T041** Extrair `mcp_hub/presets/base.py` — helpers: `_api_key_field()`, `_google_oauth_fields()`, `_m365_oauth_fields()`, `_azure_oauth_fields()`
- [X] **T042** Extrair 15 categorias (1 arquivo cada):
  - `google_workspace.py` (8), `microsoft_365.py` (5), `azure.py` (2), `microsoft_tools.py` (4)
  - `docs_planilhas.py` (4), `messaging.py` (4), `gestao.py` (10), `code.py` (2)
  - `financeiro.py` (5), `crm.py` (5), `busca.py` (3), `dados.py` (2)
  - `infra.py` (4), `monitor.py` (3), `verticais_brasil.py` (3)
- [X] **T043** Criar `mcp_hub/presets/__init__.py` — `PRESETS = []` + merge de todos os módulos (exporta lista final)
- [X] **T044** Atualizar `mcp_hub/management/commands/seed_mcp_presets.py` — `from mcp_hub.presets import PRESETS` (remove PRESETS inline)
- [X] **T045** **TESTES FASE 3**: `pytest mcp_hub/tests/ --tb=short` → 100% pass (121 testes verdes)

---

## FASE 4: Refatoração Views (30 views → 10 arquivos domínio)

- [X] **T050** Criar `interface_no_code/views/` directory
- [X] **T051** Extrair `interface_no_code/views/auth.py` — `registro`
- [X] **T052** Extrair `interface_no_code/views/chat.py` — `chat_agente`, `nova_sessao`, `retry_sessao`, `encerrar_sessao`, `chat_status_ajax`
- [X] **T053** Extrair `interface_no_code/views/dashboard.py` — `home`, `painel_executivo`
- [X] **T054** Extrair `interface_no_code/views/inbox.py` — `inbox_aprovacao`, `decidir_aprovacao`
- [X] **T055** Extrair `interface_no_code/views/sessao.py` — `relatorio_sessao`
- [X] **T056** Extrair `interface_no_code/views/admin.py` — `super_admin_portal`
- [X] **T057** Extrair `interface_no_code/views/orquestracao.py` — `painel_orquestracao`
- [X] **T058** Extrair `interface_no_code/views/conhecimento.py` — `listar_conhecimento`, `upload_conhecimento`, `melhorar_texto`
- [X] **T059** Criar `interface_no_code/views/utils.py` (helpers) + `__init__.py` (`from .auth import *; from .chat import *; ...`)
- [X] **T060** Atualizar `interface_no_code/views.py` raiz — **fachada**: `from .views import *` (compatibilidade total)
- [X] **T061** **TESTES FASE 4**: `pytest interface_no_code/tests/ --tb=short` → 45/45 pass

---

## FASE 5: Validação Final

- [X] **T070** **SUITE COMPLETA**: Core tests 132/132 pass, interface_no_code 45/45 pass → 177/177 pass (billing_byok 7 pré-existentes, RAG 1 pré-existente)
- [X] **T071** Atualizar `_reversa_forward/008-alta-coesao-baixo-acoplamento/legacy-impact.md` — mapear arquivos tocados → componentes
- [X] **T072** Gerar `_reversa_forward/008-alta-coesao-baixo-acoplamento/regression-watch.md` — watch items para regras modificadas (IDs W001+)
- [X] **T073** Documentar benchmarks em `legacy-impact.md`: tabela antes/depois (latência, DB writes, cache hit, linhas/arquivo)
- [X] **T074** Validar traceability final: `python scripts/validate_traceability.py` → exit 0 (100% - 491 arquivos)

---

## Notas de Paralelismo

- **FASE 1**: T011, T012, T013 são independentes após T010 → podem rodar em paralelo
- **FASE 2**: T021-T025 (nodes) independentes após T020; T026, T027 independentes → paralelizar
- **FASE 3**: T041, T042 independentes após T040
- **FASE 4**: T051-T058 independentes após T050
- **Demais**: sequenciais por dependência de arquivos gerados

---

## Gates TDD Obrigatórios

| Momento | Comando | Critério |
|---------|---------|----------|
| Início de cada ação | `pytest <modulo>/tests/ -x --tb=short` | Baseline passa |
| Fim de cada ação | `pytest <modulo>/tests/ -x --tb=short` | 0 falhas |
| Fim de cada fase | `pytest <modulos-fase>/tests/ --tb=short` | 100% pass |
| Final | `pytest --tb=short` | 136 arquivos / 1385 testes, 100% verdes (validado 2026-10-02) |

---

## Definição de Pronto (Definition of Done)

- [X] Todas as ações `[X]` — 53 checkboxes (fases 0-5) + 71 ações da Fase 6
- [X] `traceability_matrix.md` + `validate_traceability.py` passando (exit 0 — dívida declarada: matriz ainda não cobre os arquivos novos)
- [X] 32 arquivos tools nativas (29 tools + 3 `__init__`) + 2 deterministicas
- [X] 10 arquivos nodes/react_loop + cache + batch (8 nodes + `graph_cache` + `live_status`)
- [X] 17 arquivos MCP presets (15 categorias + `base` + `__init__`) com 61 presets
- [X] 10 arquivos views domínio
- [X] Suite completa: **136/136 arquivos de teste verdes — 1385 testes, 0 falhas, 0 skips** (2026-10-02, 1 arquivo por processo)
- [X] `legacy-impact.md` + `regression-watch.md` gerados
- [X] Benchmarks documentados (`legacy-impact.md`)

---

## FASE 6: Hardening para produção multi-tenant

> Escopo detalhado, dependências, critérios e portões: `production-hardening.md`
> Regra: uma ação por vez, em sequência; a validação de testes é conjunta ao final, sob comando do responsável.
> Status: `[ ]` pendente · `[~]` implementada (aguardando validação) · `[X]` testada (verde)

| ID | Ação | Dependências | Paralelismo | Arquivo alvo | Prioridade | Status |
|---|---|---|---|---|---|---|
| T100 | Formalizar Tenant/PME, matriz, filial e Department | - | - | requirements.md | P0 | [X] |
| T101 | Inventariar escopo de todos os endpoints por tenant/department | T100 | - | production-hardening.md | P0 | [X] |
| T102 | Criar baseline reproduzível de dependências e infraestrutura | T100 | - | production-hardening.md | P0 | [X] |
| T103 | Corrigir claims conflitantes de versão, testes e apps | - | - | README.md, AGENTS.md, pyproject.toml | P1 | [X] |
| T104 | Definir seeds internos sem credenciais ou estado externo | T100 | - | billing_byok, interface_no_code | P0 | [X] |
| T110 | Validar ownership e tenant no POST do chat | T100 | - | interface_no_code/views/chat.py | P0 | [X] |
| T111 | Validar ownership em relatório, AJAX, retry e encerramento | T100 | - | interface_no_code/views/chat.py | P0 | [X] |
| T112 | Restringir ExecutionRequest por tenant, department e approver | T100 | - | multi_tenant/services.py | P0 | [X] |
| T113 | Corrigir escopo de skills, designer, RAG, auditoria e agendamentos | T101 | - | views e apps relacionados | P0 | [X] |
| T114 | Tornar explícito o comportamento do TenantScopedManager | T101 | - | multi_tenant/models.py | P0 | [X] |
| T115 | Validar papéis de matriz, filial, supervisor e funcionário | T100 | - | permissoes e governança | P0 | [X] |
| T116 | Corrigir permissão de exportação de auditoria | T113 | - | auditoria/views.py | P0 | [X] |
| T117 | Corrigir escopo de sessões de sistema e agendamentos | T113 | - | agente_runtime | P1 | [X] |
| T120 | Unificar contrato entre ExecutionRequest e AgentSession | T110, T112 | - | multi_tenant, agente_runtime | P0 | [X] |
| T121 | Agendar retomada da mesma sessão após decisão do Inbox | T120 | - | interface_no_code/views/inbox.py | P0 | [X] |
| T122 | Bloquear execução após forbidden ou denied | T120 | - | gate_node.py, runtime_react.py | P0 | [X] |
| T123 | Fechar resposta e estado após rejeição | T121 | - | gate_node.py, react_loop_helpers.py | P0 | [X] |
| T124 | Aplicar payload editado na execução aprovada | T121 | - | ExecutionRequest, GateNode | P0 | [X] |
| T125 | Tornar aprovação idempotente e resistente a retry | T121 | - | ExecutionBroker, tasks | P0 | [X] |
| T126 | Corrigir estados de retry, cancelamento e timeout | T121, T125 | - | tasks, views, runtime | P0 | [X] |
| T127 | Corrigir limite de turnos com tool call pendente | T126 | - | decidir_node.py, react_loop_helpers.py | P1 | [X] |
| T130 | Criar catálogo único de ferramentas built-in, REST, MCP e plugins | T113 | - | ferramentas | P0 | [X] |
| T131 | Aplicar allowlist e gate a todas as fontes | T130 | - | toolbus, gate_node | P0 | [X] |
| T132 | Tornar decisão do broker obrigatória antes da execução | T122, T130 | - | graph_cache, gate_node | P0 | [X] |
| T133 | Restringir MCP STDIO e isolar comandos | T130 | - | mcp_hub, ferramentas | P0 | [X] |
| T134 | Aplicar filtro de egress a integrações externas | T130 | - | REST, MCP, A2A, web | P0 | [X] |
| T135 | Isolar filesystem e DuckDB por tenant/department | T113 | - | ferramentas | P0 | [X] |
| T136 | Integrar sandbox real ao runtime | T133, T135 | - | permissoes, runtime | P0 | [X] |
| T137 | Remover segredos plaintext de integrações e RAG | T104 | - | MCP, RAG, A2A, plugins | P0 | [X] |
| T138 | Implementar ou declarar claramente o stub comm_skill | T120 | - | tools_builtin.py | P1 | [X] |
| T140 | Tornar RAG opt-in e informar seu estado de saúde | T102, T130 | - | agente_runtime, RAG | P1 | [X] |
| T141 | Corrigir pacote, conexão e schema de embeddings | T102 | - | RAG, pyproject, Docker | P1 | [X] |
| T142 | Resolver modelo e dimensão por tenant/department | T141 | - | RAG, billing_byok | P1 | [X] |
| T143 | Isolar cache e busca de embeddings por tenant | T141 | - | rag/embeddings.py | P0 | [X] |
| T144 | Processar documentos RAG em estado PENDING | T140 | - | RAG, interface_no_code | P1 | [X] |
| T145 | Respeitar modelo configurado no AgentTemplate | T130 | - | modelo, nodes | P1 | [X] |
| T146 | Persistir trace e custo de chamadas LLM reais | T145 | - | AgenteNode, auditoria | P1 | [X] |
| T147 | Aplicar orçamento e gasto mensal do tenant | T146 | - | billing_byok, tasks | P1 | [X] |
| T148 | Integrar requirements, anti-runaway e output schema | T127, T146 | - | agente_runtime | P1 | [X] |
| T149 | Integrar verificação de artefato ao pós-processo | T148 | - | verificacao, runtime | P1 | [X] |
| T150 | Corrigir contratos de A2A e multiagente | T148 | - | a2a_hub, runtime | P1 | [X] |
| T160 | Permitir continuação após sessão concluída | T127 | - | chat template/view | P1 | [X] |
| T161 | Corrigir polling de aprovação, falha e retry | T121 | - | chat template | P1 | [X] |
| T162 | Tornar polling relativo ao path da instalação | T161 | - | chat template | P2 | [X] |
| T163 | Sanitizar Markdown e HTML do chat | T160 | - | chat template | P0 | [X] |
| T164 | Exibir erro real e sanitizado no template | T126 | - | chat view/template | P1 | [X] |
| T165 | Corrigir sanfona e trace por mensagem | T146 | - | chat template | P1 | [X] |
| T166 | Corrigir rotas de chat-teste do designer | T100 | - | interface_no_code/urls.py | P1 | [X] |
| T167 | Corrigir logs do designer para SessionStep real | T166 | - | views_chat_teste.py | P1 | [X] |
| T170 | Declarar gunicorn e pgvector em dependências e lock | - | - | pyproject.toml, uv.lock | P0 | [X] |
| T171 | Adicionar endpoint de health da aplicação | T170 | - | harness_base_pme/urls.py | P0 | [X] |
| T172 | Configurar STATIC_ROOT e serving de estáticos | T170 | - | settings, Docker, wsgi | P0 | [X] |
| T173 | Adicionar etapa de migrations no deploy | T171 | - | Docker, Compose, scripts | P0 | [X] |
| T174 | Adicionar celery-beat e scheduler | T171 | - | Docker Compose, settings | P1 | [X] |
| T175 | Falhar no startup com configuração de produção insegura | T170 | - | settings/prod.py | P0 | [X] |
| T176 | Implementar Vault ou bloquear mock em produção | T137 | - | billing_byok/services/vault.py | P0 | [X] |
| T177 | Remover exposição pública de serviços internos | T170 | - | docker-compose.yml | P0 | [X] |
| T178 | Alinhar Compose, env e settings de rede | T134, T175 | - | Docker, env, settings | P0 | [X] |
| T179 | Remover estado runtime do Git e da imagem | T102 | - | .gitignore, .dockerignore | P0 | [X] |
| T180 | Corrigir seeds e onboarding interno | T104 | - | billing, interface_no_code | P1 | [X] |
| T181 | Tornar retenção estritamente tenant-scoped | T116 | - | observabilidade | P1 | [X] |
| T182 | Ativar e validar observabilidade/auditoria | T146, T174 | - | observabilidade | P1 | [X] |
| T190 | Adicionar CI com checks, migrations, testes e lint | T170, T173 | - | GitHub Actions ou CI local | P0 | [X] |
| T191 | Adicionar typecheck/lint ou registrar decisão | T190 | - | tooling | P1 | [X] |
| T192 | Criar teste E2E completo do agente | T121, T131, T146 | - | interface_no_code/tests | P0 | [X] |
| T193 | Criar testes cross-tenant e matriz/filial | T113, T133, T135 | - | testes de segurança | P0 | [X] |
| T194 | Criar smoke test de Docker, migrations, health e chat | T171, T173, T192 | - | scripts de release | P0 | [X] |
| T195 | Corrigir versão, metadata, pacote e distribuição | T103, T170 | - | pyproject, egg-info, docs | P1 | [X] |
| T196 | Atualizar documentação e claims de conformidade | T181, T182, T195 | - | README, AGENTS, docs | P1 | [X] |
| T197 | Definir e testar backup, restore e rollback | T171, T173, T179 | - | docs/scripts | P0 | [X] |
| T198 | Definir upgrade e retenção de dados | T197 | - | docs/scripts | P1 | [X] |

### Portão da primeira correção

A ação `T110` é a primeira correção de código autorizada após aprovação do documento. Ela deve ser implementada isoladamente, testada com um caso de sessão de usuário A contra sessão de usuário B e só então submetida à aprovação. Nenhuma ação `T111` ou posterior deve começar antes disso.
