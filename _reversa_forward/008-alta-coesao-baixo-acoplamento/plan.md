# Plan — Alta Coesão / Baixo Acoplamento + Matriz de Rastreabilidade

> Feature: `008-alta-coesao-baixo-acoplamento`
> Base: `requirements.md`
> Data: `2026-09-21`

---

## Estratégia Técnica

### Princípios Norteadores
1. **TDD por fase**: Testes existentes passam antes de avançar; novos testes para novo comportamento
2. **Migração incremental**: Um arquivo/módulo por vez, validando a cada passo
3. **Zero breaking changes**: Fachadas compatíveis mantidas (`react_loop.py`, `views.py`, `toolbus.py`)
4. **Rastreabilidade first**: Matriz criada ANTES de qualquer refatoração

### Stack Decidida
- **Python 3.13+**, Django 5.1, LangGraph 0.2.60
- **Redis existente** (Celery + django-redis cache) — sem Channels
- **Class-based nodes** com `__slots__` + `weakref` para performance
- **Graph cache** em memória (process-local) por fingerprint de tools

---

## Fases de Execução

### FASE 0: Preparação e Matriz de Rastreabilidade (Bloqueante)
**Objetivo**: Criar infraestrutura de rastreabilidade antes de tocar no código

| Ação | ID | Descrição | Dependências |
|------|-----|-----------|--------------|
| Criar `traceability_matrix.md` | T001 | Matriz central com todos os 150+ arquivos `.py` mapeados | — |
| Criar `validate_traceability.py` | T002 | Script validação: linha 1 `# TRACE:`, hash, responsabilidade | T001 |
| Adicionar `# TRACE:` em todos `.py` | T003 | Script automatizado injeta comentário na linha 1 | T001 |
| Validar matriz completa | T004 | `python scripts/validate_traceability.py` → exit 0 | T002, T003 |

**Critério de saída**: 100% arquivos com TRACE válido, validação passa

---

### FASE 1: Refatoração Tools Nativas (Maior Impacto, Menor Risco)
**Objetivo**: `tools_nativos.py` (1008 linhas) → 30 arquivos coesos

| Ação | ID | Descrição | Dependências |
|------|-----|-----------|--------------|
| Criar estrutura pastas `nativos/tier1-3/` | T010 | `mkdir -p ferramentas/nativos/{tier1,tier2,tier3}` | Fase 0 |
| Extrair 10 tools Tier 1 | T011 | `validar_cpf_cnpj` a `converter_csv_excel` → arquivos próprios | T010 |
| Extrair 8 tools Tier 2 | T012 | `ler_pdf_tabelas` a `contar_tokens` → arquivos próprios | T010 |
| Extrair 12 tools Tier 3 | T013 | `ler_docx` a `validar_email` + 4 de `deterministicas` | T010 |
| Criar `__init__.py` por tier | T014 | Importa e registra todas as tools do tier | T011, T012, T013 |
| Atualizar `nativos/__init__.py` | T015 | `from .tier1 import *; from .tier2 import *; from .tier3 import *` | T014 |
| Mover 4 tools `deterministicas` | T016 | `formatar_texto`, `contar_palavras`, `extrair_regex`, `truncar_texto` → `tier3/` | T013 |
| Ajustar `deterministicas/__init__.py` | T017 | Mantém só `data_hora_atual`, `calcular` | T016 |
| Testes: `ferramentas/tests/` | T018 | `pytest ferramentas/tests/ --tb=short` → 100% pass | T017 |

**Critério de saída**: 32 arquivos tools, testes passam, `toolbus.py` carrega tudo via auto-import

---

### FASE 2: Refatoração React Loop (Maior Ganho Performance)
**Objetivo**: `react_loop.py` (1114 linhas) → Class-based nodes + GraphCache + BatchLiveStatus

| Ação | ID | Descrição | Dependências |
|------|-----|-----------|--------------|
| Criar `grafo/nodes/base.py` | T020 | `BaseNode` com `__slots__`, `weakref`, `__call__` abstrato | Fase 0 |
| Criar `grafo/nodes/agente_node.py` | T021 | `AgenteNode` — LLM + retry + live_status steps | T020 |
| Criar `grafo/nodes/gate_node.py` | T022 | `GateNode` — aprovação humana via `interrupt()` | T020 |
| Criar `grafo/nodes/ferramenta_node.py` | T023 | `FerramentaNode` — execução tools + audit | T020 |
| Criar `grafo/nodes/decidir_node.py` | T024 | `DecidirNode` — roteamento puro (stateless) | T020 |
| Criar `grafo/nodes/apos_gate_node.py` | T025 | `AposGateNode` — pós-aprovação | T020 |
| Criar `grafo/graph_cache.py` | T026 | `GraphCache` — fingerprint → CompiledGraph | Fase 0 |
| Criar `grafo/live_status.py` | T027 | `BatchLiveStatus` — acumula steps, flush 1x/turno | Fase 0 |
| Refatorar `grafo/runtime_react.py` | T028 | `RuntimeReact` usa cache + batch + nodes | T021-T027 |
| Manter `grafo/react_loop.py` fachada | T029 | `from .runtime_react import RuntimeReact; from .nodes import *` | T028 |
| Testes: `agente_runtime/tests/` | T030 | `pytest agente_runtime/tests/ --tb=short` → 100% pass | T029 |
| Benchmark performance | T031 | Medir: cache hit, DB writes/turno, latência | T030 |

**Critério de saída**: Cache hit > 95%, 1 DB write/turno, latência -50%, 254 testes passam

---

### FASE 3: Refatoração MCP Presets (Dados Estáticos, Baixo Risco)
**Objetivo**: `seed_mcp_presets.py` (796 linhas) → 18 arquivos por categoria

| Ação | ID | Descrição | Dependências |
|------|-----|-----------|--------------|
| Criar `mcp_hub/presets/` | T040 | `mkdir -p mcp_hub/presets` | Fase 0 |
| Extrair `base.py` (helpers) | T041 | `_api_key_field`, `_google_oauth_fields`, etc. | T040 |
| Extrair 16 categorias | T042 | `google_workspace` a `verticais_brasil` (1 por arquivo) | T040 |
| Criar `presets/__init__.py` | T043 | `PRESETS = merge` de todos os módulos | T041, T042 |
| Atualizar command `seed_mcp_presets.py` | T044 | `from mcp_hub.presets import PRESETS` | T043 |
| Testes: `mcp_hub/tests/` | T045 | `pytest mcp_hub/tests/ --tb=short` → 100% pass | T044 |

**Critério de saída**: 18 arquivos, command funciona idêntico, testes passam

---

### FASE 4: Refatoração Views (Organização, Baixo Risco)
**Objetivo**: `views.py` (768 linhas) → 10 arquivos por domínio

| Ação | ID | Descrição | Dependências |
|------|-----|-----------|--------------|
| Criar `interface_no_code/views/` | T050 | `mkdir -p interface_no_code/views` | Fase 0 |
| Extrair `auth.py` | T051 | `registro` | T050 |
| Extrair `chat.py` | T052 | `chat_agente`, `nova_sessao`, `retry_sessao`, `encerrar_sessao`, `chat_status_ajax` | T050 |
| Extrair `dashboard.py` | T053 | `home`, `painel_executivo` | T050 |
| Extrair `inbox.py` | T054 | `inbox_aprovacao`, `decidir_aprovacao` | T050 |
| Extrair `sessao.py` | T055 | `relatorio_sessao` | T050 |
| Extrair `admin.py` | T056 | `super_admin_portal` | T050 |
| Extrair `orquestracao.py` | T057 | `painel_orquestracao` | T050 |
| Extrair `conhecimento.py` | T058 | `listar_conhecimento`, `upload_conhecimento`, `melhorar_texto` | T050 |
| Criar `utils.py` + `__init__.py` | T059 | Helpers compartilhados + exporta tudo | T051-T058 |
| Atualizar `views.py` raiz | T060 | Fachada: `from .views import *` | T059 |
| Testes: `interface_no_code/tests/` | T061 | `pytest interface_no_code/tests/ --tb=short` → 100% pass | T060 |

**Critério de saída**: 10 arquivos, URLs inalteradas, testes passam

---

### FASE 5: Validação Final e Documentação
**Objetivo**: Suite completa, benchmarks, legacy-impact, regression-watch

| Ação | ID | Descrição | Dependências |
|------|-----|-----------|--------------|
| Suite completa | T070 | `pytest agente_runtime/ ferramentas/ interface_no_code/ mcp_hub/ --tb=short` | Fases 1-4 |
| Atualizar `legacy-impact.md` | T071 | Mapear todos arquivos tocados → componentes architecture.md | T070 |
| Gerar `regression-watch.md` | T072 | Watch items para regras modificadas | T071 |
| Benchmarks documentados | T073 | Tabela antes/depois: latência, DB writes, cache hit | T070 |
| Validar traceability final | T074 | `validate_traceability.py` → 100% | T070 |

---

## Estimativa de Esforço

| Fase | Ações | Esforço (h) | Risco |
|------|-------|-------------|-------|
| 0: Matriz | 4 | 8-12 | Baixo |
| 1: Tools Nativas | 9 | 16-24 | Baixo |
| 2: React Loop | 12 | 24-32 | Médio |
| 3: MCP Presets | 6 | 8-12 | Baixo |
| 4: Views | 11 | 12-16 | Baixo |
| 5: Final | 5 | 8-12 | Baixo |
| **TOTAL** | **47** | **76-108** | — |

---

## Ordenação de Paralelismo

```
FASE 0 (sequencial)
  ↓
FASE 1 (T011, T012, T013 paralelos após T010)
  ↓
FASE 2 (T021-T025 paralelos após T020; T026, T027 paralelos)
  ↓
FASE 3 (T041, T042 paralelos)
  ↓
FASE 4 (T051-T058 paralelos após T050)
  ↓
FASE 5 (sequencial)
```

---

## Gates de Qualidade (TDD)

| Gate | Comando | Critério |
|------|---------|----------|
| Pré-refatoração | `pytest --co -q` | Conta testes baseline |
| Pós-cada-ação | `pytest <módulo>/tests/ -x --tb=short` | 0 falhas |
| Pós-fase | `pytest <módulos-fase>/tests/ --tb=short` | 254/254 pass |
| Final | `pytest --tb=short` | 254/254 pass + coverage ≥ baseline |

---

## Rastreabilidade de Decisões

| Decisão | Justificativa | ADR |
|---------|---------------|-----|
| Class-based nodes vs functions | Cache de instâncias, `__slots__`, testabilidade | ADR-001 |
| Graph cache em memória | Simplicidade, Redis já usado por Celery, não adiciona dep | ADR-002 |
| Batch live_status 1x/turno | -92% DB writes, mantém polling 2s funcional | ADR-003 |
| 1 arquivo por tool | Máxima coesão, rastreabilidade granular | ADR-004 |
| Manter `deterministicas` com 2 tools | `HARNESS_TOOLS` sempre ativas, semântica distinta | ADR-005 |
| Sem Channels/WebSocket | Infra não tem, Opção B futura se necessário | ADR-006 |