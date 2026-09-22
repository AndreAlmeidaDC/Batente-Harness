# Regression Watch — Feature 008: Alta Coesão / Baixo Acoplamento

> Identificador: `008-alta-coesao-baixo-acoplamento`
> Data: `2026-09-22`
> Feature Branch: `main` (commit `5d9c78b`)

---

## Watch Items Principais (IDs W001+)

| ID | Origem (arquivo, seção) | Regra Esperada Após Mudança | Tipo de Verificação | Sinal de Violação |
|----|-------------------------|----------------------------|---------------------|-------------------|
| **W001** | `ferramentas/nativos/tier1/__init__.py` | 10 tools importadas e registradas via `@registrar_tool` | Presença | Menos de 10 tools registradas no ToolBus |
| **W002** | `ferramentas/nativos/tier2/__init__.py` | 8 tools importadas e registradas | Presença | Menos de 8 tools registradas |
| **W003** | `ferramentas/nativos/tier3/__init__.py` | 12 tools importadas e registradas (incl. 4 movidas de deterministicas) | Presença | Menos de 12 tools registradas |
| **W004** | `ferramentas/builtins/__init__.py` | 7 builtins (HARNESS_TOOLS) importadas | Presença | Menos de 7 builtins registradas |
| **W005** | `ferramentas/tools_deterministicas.py` | Apenas `data_hora_atual` e `calcular` definidas | Redação | Outras tools definidas neste arquivo |
| **W006** | `ferramentas/nativos/__init__.py` | `from .tier1 import *; from .tier2 import *; from .tier3 import *` | Redação | Importações diferentes ou ausentes |
| **W006** | `ferramentas/toolbus.py` | Auto-import de `ferramentas.builtins`, `ferramentas.nativos`, `ferramentas.tools_deterministicas` | Presença | Tools não registradas no startup |
| **W007** | `agente_runtime/grafo/nodes/base.py` | `BaseNode` com `__slots__ = ("tools", "runtime_ref")` | Redação | Atributos adicionais ou remoção de slots |
| **W008** | `agente_runtime/grafo/nodes/agente_node.py` | `AgenteNode` implementa retry 3x backoff + live_status steps | Comportamento | LLM invoke sem retry ou sem live_status steps |
| **W009** | `agente_runtime/grafo/nodes/gate_node.py` | `GateNode` usa `interrupt()` para aprovação humana | Comportamento | Gate não interrompe para tools mutáveis |
| **W010** | `agente_runtime/grafo/nodes/ferramenta_node.py` | `FerramentaNode` executa `tool.invoke()` + ToolCallLog + AgentTraceEvent | Comportamento | Tool exec sem auditoria |
| **W011** | `agente_runtime/grafo/nodes/decidir_node.py` | `DecidirNode` stateless retorna `"gate"` | `__end__"` | Redação | Lógica de roteamento alterada |
| **W012** | `agente_runtime/grafo/nodes/apos_gate_node.py` | `AposGateNode` retorna `"ferramenta"` | `__end__"` | Redação | Lógica pós-gate alterada |
| **W013** | `agente_runtime/grafo/graph_cache.py` | `GraphCache._fingerprint()` inclui `model_builder` no hash | Redação | Cache não invalida ao mudar model_builder |
| **W014** | `agente_runtime/grafo/graph_cache.py` | `GraphCache` armazena `(grafo, weakref)` e valida `weakref()` vivo | Comportamento | Cache usa runtime morto |
| **W015** | `agente_runtime/grafo/live_status.py` | `BatchLiveStatus` acumula steps e `flush()` faz 1 `save(update_fields=["state_data"])` | Comportamento | Múltiplos DB writes por turno |
| **W016** | `agente_runtime/grafo/runtime_react.py` | `RuntimeReact.rodar()` usa `GraphCache.get_or_build(tools, weakref.ref(self), self.model_builder)` | Comportamento | Grafo recompilado a cada sessão |
| **W017** | `agente_runtime/grafo/runtime_react.py` | `RuntimeReact.rodar()` usa `BatchLiveStatus` com `flush()` 1x/turno | Comportamento | Live status não salvo ou salvo múltiplas vezes |
| **W018** | `agente_runtime/grafo/react_loop.py` | Fachada reexporta `RuntimeReact`, nodes, cache, helpers | Redação | Imports quebrados ou API alterada |
| **W019** | `agente_runtime/grafo/react_loop_helpers.py` | 30+ helpers extraídos (`_persistir`, `_adicionar_step`, etc.) | Presença | Helpers movidos/removidos sem atualizar imports |
| **W019** | `ferramentas/tools_deterministicas.py` | Apenas `data_hora_atual` e `calcular` definidas | Redação | Tools removidas não movidas para tier3 |
| **W020** | `mcp_hub/presets/__init__.py` | `PRESETS` = merge de 16 categorias + Mercado Eletronico custom | Presença | Presets faltando ou ordem alterada |
| **W021** | `mcp_hub/presets/base.py` | Helpers `_api_key_field`, `_google_oauth_fields`, `_m365_oauth_fields`, `_azure_oauth_fields` exportados | Presença | Helpers movidos/renomeados |
| **W022** | `mcp_hub/management/commands/seed_mcp_presets.py` | Importa `from mcp_hub.presets import PRESETS` | Redação | PRESETS inline hardcoded |
| **W023** | `interface_no_code/views/__init__.py` | Re-exporta todos módulos: `from .auth import *; from .chat import *; ...` | Redação | Imports quebrados ou views faltando |
| **W024** | `interface_no_code/views.py` | Fachada: `from .views import *` (compatibilidade total) | Redação | Views não importadas ou API quebrada |
| **W024** | `scripts/validate_traceability.py` | Valida 100% arquivos `.py` com `# TRACE:` na linha 1 | Comportamento | Validação falha silenciosamente |
| **W025** | `ferramentas/tools_nativos.py` | **ARQUIVO REMOVIDO** - conteúdo em `ferramentas/nativos/tier1-3/` | Ausência | Arquivo existe com conteúdo antigo |
| **W026** | `agente_runtime/grafo/react_loop.py` (original) | **ARQUIVO SUBSTITUÍDO** por fachada | Ausência | Arquivo monolítico > 1000 linhas existe |
| **W027** | `mcp_hub/management/commands/seed_mcp_presets.py` | **ARQUIVO SUBSTITUÍDO** importa de `mcp_hub.presets` | Ausência | PRESETS inline > 500 linhas |
| **W027** | `interface_no_code/views.py` (original) | **ARQUIVO SUBSTITUÍDO** por fachada `from .views import *` | Ausência | Arquivo monolítico > 700 linhas existe |
| **W028** | `agente_runtime/grafo/runtime_react.py` | `_persistir()` detecta status: WAITING_FOR_APPROVAL / RUNNING (tool_calls) / COMPLETED | Comportamento | Sessão não transiciona status corretamente |
| **W028** | `agente_runtime/grafo/nodes/agente_node.py` | LLM step inclui `model`, `duration_ms`, `input_tokens`, `output_tokens`, `tool_calls` | Comportamento | LLM step sem metadados |
| **W029** | `agente_runtime/grafo/nodes/ferramenta_node.py` | Tool step inclui `tool_name`, `duration_ms`, `result_chars`, `result_preview`, `result` | Comportamento | Tool step sem metadados |
| **W030** | `agente_runtime/grafo/graph_cache.py` | Cache entry = `(grafo, weakref)`; valida `weakref()` vivo antes de usar | Comportamento | Cache usa runtime coletado pelo GC |

---

## Histórico de Re-extrações

*Vazio — primeira extração pós-refatoração.*

---

## Itens Arquivados

*Nenhum item arquivado nesta versão.*