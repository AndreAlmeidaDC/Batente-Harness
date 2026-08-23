# Legacy-Impact: Motor de Agentes

> Identificador: `003-motor-de-agentes`
> Data: `2026-08-20`

## Componentes legados tocados

| Componente | Impacto | Estratégia |
|------------|---------|-----------|
| `agente_runtime/grafo/loop.py` + `runtime.py` | Refatoração: grafo linear → blueprints; persistência manual → checkpointer; polling → `interrupt()` | Evolução incremental; `estado.state_data` vira cache |
| `billing_byok/services/roteador.py` | `RoteadorLLM` é preservado como núcleo de custo/uso; `ServicoDeModelos` cria chat models reutilizando Vault e referências | Sem quebra de contrato; roteador continua usado onde necessário |
| `ferramentas/registro.py` | Registry próprio → ToolBus LangChain; ferramentas existentes convertidas para `@tool` | Converter mantendo o nome/contrato das 3 ferramentas atuais |
| `verificacao/verificadores.py` | Verificadores passam a nós do grafo | Registry preservado; nós invocam os verificadores |
| `agente_runtime/tasks.py` | `descongelar_sessao` por polling → retomada por thread (checkpointer) | Mantém task, muda o mecanismo de retomada |
| `interface_no_code` | Designer ganha seleção de kit/modelo; compila AgentSpec + SKILL.md | Evolução da view, sem quebra das telas existentes |
| `contexto/pipeline.py` | Intocado na Fase 0; integra `recuperar_contexto` depois | Sem impacto agora |

## Invariantes protegidos (regressão)

- Multi-tenant rígido: `TenantScopedManager` e filtros por department continuam impostos.
- "Código impõe, Prompt sugere": allowlist e gates em código, nunca em prompt.
- Chaves nunca em claro: somente referências de Vault.
- Isolamento do app `rag` (não importa `memoria`) preservado.
- Reversa intocado: nenhum arquivo dos 69 skills é modificado.

## Fora do alcance desta feature

- Conversão dos skills Reversa em grafos (framework intocado).
- Integração LangSmith/SaaS de observabilidade.
- Treinamento de modelos.