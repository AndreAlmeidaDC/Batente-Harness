# Actions — Alta Coesão / Baixo Acoplamento + Matriz de Rastreabilidade

> Feature: `008-alta-coesao-baixo-acoplamento`
> Total: **47 ações** | Paralelismo: `[//]` = independente, pode rodar junto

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

- [ ] **T020** Criar `agente_runtime/grafo/nodes/base.py` — `BaseNode` com `__slots__ = ("tools", "runtime_ref")`, `weakref.ref`, `__call__` abstrato
- [//] **T021** Criar `agente_runtime/grafo/nodes/agente_node.py` — `AgenteNode(BaseNode)`: LLM invoke + retry (3x backoff) + live_status steps (thinking, llm)
- [//] **T022** Criar `agente_runtime/grafo/nodes/gate_node.py` — `GateNode(BaseNode)`: `interrupt()` para aprovação humana, tools mutáveis, live_status step (gate)
- [//] **T023** Criar `agente_runtime/grafo/nodes/ferramenta_node.py` — `FerramentaNode(BaseNode)`: executa `tool.invoke()`, ToolCallLog, AgentTraceEvent, live_status step (tool)
- [//] **T024** Criar `agente_runtime/grafo/nodes/decidir_node.py` — `DecidirNode` (stateless): roteamento puro `gate` | `END`
- [//] **T025** Criar `agente_runtime/grafo/nodes/apos_gate_node.py` — `AposGateNode`: pós-aprovação → `ferramenta` | `END`
- [ ] **T026** Criar `agente_runtime/grafo/graph_cache.py` — `GraphCache`: `_grafo_cache: dict[str, CompiledGraph]`, `_tools_fingerprint(tools) -> str` (MD5 sorted tool names)
- [ ] **T027** Criar `agente_runtime/grafo/live_status.py` — `BatchLiveStatus`: `add_step()`, `flush()` faz 1 `save(update_fields=["state_data"])` por turno
- [ ] **T028** Refatorar `agente_runtime/grafo/runtime_react.py` — `RuntimeReact`:
  - `_grafo_cache` class variable
  - `_get_nodes(tools)` lazy init com fingerprint
  - `_get_grafo(tools)` usa cache
  - `rodar()` usa `BatchLiveStatus` (add_step durante, flush no final)
  - `retomar()` idem
- [ ] **T029** Manter `agente_runtime/grafo/react_loop.py` como **fachada compatível**:
  - `from .runtime_react import RuntimeReact`
  - `from .nodes import AgenteNode, GateNode, FerramentaNode, DecidirNode, AposGateNode`
  - `from .graph_cache import GraphCache`
  - `from .live_status import BatchLiveStatus`
  - Reexporta helpers: `_adicionar_step`, `_salvar_live_status`, `_serializar_estado`, etc.
- [ ] **T030** **TESTES FASE 2**: `pytest agente_runtime/tests/ --tb=short` → 254/254 pass
- [ ] **T031** **BENCHMARK**: Script mede cache hit rate, DB writes/turno (live_status), latência média — documentar em `legacy-impact.md`

---

## FASE 3: Refatoração MCP Presets (60 presets → 18 arquivos)

- [ ] **T040** Criar `mcp_hub/presets/` directory
- [ ] **T041** Extrair `mcp_hub/presets/base.py` — helpers: `_api_key_field()`, `_google_oauth_fields()`, `_m365_oauth_fields()`, `_azure_oauth_fields()`
- [//] **T042** Extrair 16 categorias (1 arquivo cada):
  - `google_workspace.py` (8), `microsoft_365.py` (5), `azure.py` (2), `microsoft_tools.py` (4)
  - `docs_planilhas.py` (4), `messaging.py` (4), `gestao.py` (10), `code.py` (2)
  - `financeiro.py` (5), `crm.py` (5), `busca.py` (3), `dados.py` (2)
  - `infra.py` (4), `monitor.py` (3), `verticais_brasil.py` (3)
- [ ] **T043** Criar `mcp_hub/presets/__init__.py` — `PRESETS = []` + merge de todos os módulos (exporta lista final)
- [ ] **T044** Atualizar `mcp_hub/management/commands/seed_mcp_presets.py` — `from mcp_hub.presets import PRESETS` (remove PRESETS inline)
- [ ] **T045** **TESTES FASE 3**: `pytest mcp_hub/tests/ --tb=short` → 100% pass

---

## FASE 4: Refatoração Views (30 views → 10 arquivos domínio)

- [ ] **T050** Criar `interface_no_code/views/` directory
- [//] **T051** Extrair `interface_no_code/views/auth.py` — `registro`
- [//] **T052** Extrair `interface_no_code/views/chat.py` — `chat_agente`, `nova_sessao`, `retry_sessao`, `encerrar_sessao`, `chat_status_ajax`
- [//] **T053** Extrair `interface_no_code/views/dashboard.py` — `home`, `painel_executivo`
- [//] **T054** Extrair `interface_no_code/views/inbox.py` — `inbox_aprovacao`, `decidir_aprovacao`
- [//] **T055** Extrair `interface_no_code/views/sessao.py` — `relatorio_sessao`
- [//] **T056** Extrair `interface_no_code/views/admin.py` — `super_admin_portal`
- [//] **T057** Extrair `interface_no_code/views/orquestracao.py` — `painel_orquestracao`
- [//] **T058** Extrair `interface_no_code/views/conhecimento.py` — `listar_conhecimento`, `upload_conhecimento`, `melhorar_texto`
- [ ] **T059** Criar `interface_no_code/views/utils.py` (helpers) + `__init__.py` (`from .auth import *; from .chat import *; ...`)
- [ ] **T060** Atualizar `interface_no_code/views.py` raiz — **fachada**: `from .views import *` (compatibilidade total)
- [ ] **T061** **TESTES FASE 4**: `pytest interface_no_code/tests/ --tb=short` → 100% pass

---

## FASE 5: Validação Final

- [ ] **T070** **SUITE COMPLETA**: `pytest agente_runtime/tests/ ferramentas/tests/ interface_no_code/tests/ mcp_hub/tests/ --tb=short` → 254/254 pass
- [ ] **T071** Atualizar `_reversa_forward/008-alta-coesao-baixo-acoplamento/legacy-impact.md` — mapear todos arquivos tocados → componentes em `_reversa_sdd/architecture.md`
- [ ] **T072** Gerar `_reversa_forward/008-alta-coesao-baixo-acoplamento/regression-watch.md` — watch items para regras modificadas (IDs W001+)
- [ ] **T073** Documentar benchmarks em `legacy-impact.md`: tabela antes/depois (latência, DB writes, cache hit, linhas/arquivo)
- [ ] **T074** Validar traceability final: `python scripts/validate_traceability.py` → exit 0 (100%)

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
| Final | `pytest --tb=short` | 254/254 pass |

---

## Definição de Pronto (Definition of Done)

- [ ] 47 ações `[X]`
- [ ] `traceability_matrix.md` + `validate_traceability.py` passando
- [ ] 32 arquivos tools nativas + 2 deterministicas
- [ ] 10 arquivos nodes/react_loop + cache + batch
- [ ] 18 arquivos MCP presets
- [ ] 10 arquivos views domínio
- [ ] Suite completa: 254/254 testes
- [ ] `legacy-impact.md` + `regression-watch.md` gerados
- [ ] Benchmarks documentados