# Legacy Impact: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Feature greenfield, sem legado pré-existente. Âncora: `prd.md` + specs SDD em `_reversa_sdd/sdd/`.

## Arquivos afetados

| Arquivo afetado | Componente | Tipo | Severidade | Justificativa |
|-----------------|------------|------|------------|---------------|
| `multi_tenant/models.py` | multi-tenant-auth | componente-novo | LOW | Modelos de tenant/departamento/funcionário/governança |
| `billing_byok/models.py` | billing-byok | componente-novo | LOW | Planos, faturas e configuração BYOK |
| `billing_byok/services/roteador.py` | billing-byok | componente-novo | MEDIUM | Roteamento BYOK vs plataforma |
| `billing_byok/services/vault.py` | billing-byok | componente-novo | HIGH | Guarda de chaves fora do banco |
| `billing_byok/services/gatekeeper.py` | billing-byok | componente-novo | MEDIUM | Bloqueio de tenant inativo |
| `agente_runtime/models.py` | agent-runtime | componente-novo | LOW | Templates e sessões |
| `agente_runtime/grafo/loop.py` | agent-runtime | componente-novo | HIGH | Loop LangGraph do agente |
| `agente_runtime/grafo/runtime.py` | agent-runtime | componente-novo | HIGH | Orquestração com aprovação |
| `agente_runtime/seguranca/*.py` | agent-runtime | componente-novo | MEDIUM | Anti-runaway e watchdog de custo |
| `agente_runtime/tasks.py` | agent-runtime | componente-novo | MEDIUM | Celery com descongelamento |
| `contexto/pipeline.py` | context-pipeline | componente-novo | MEDIUM | 5 camadas de volatilidade |
| `contexto/compactor.py` | context-pipeline | componente-novo | MEDIUM | Compressão em escada |
| `ferramentas/registro.py` | tools-mcp | componente-novo | MEDIUM | Registry de ferramentas |
| `ferramentas/mcp.py` | tools-mcp | componente-novo | MEDIUM | Conector MCP com gate por plano |
| `permissoes/interceptador.py` | permissions-sandbox | componente-novo | HIGH | Allowlist e anti path-traversal |
| `permissoes/sandbox.py` | permissions-sandbox | componente-novo | HIGH | Sandbox descartável |
| `permissoes/filtro_saida.py` | permissions-sandbox | componente-novo | HIGH | Egress filtering |
| `memoria/rag.py` | memory-rag | componente-novo | MEDIUM | RAG escopado por departamento |
| `verificacao/verificadores.py` | verification | componente-novo | MEDIUM | Verificadores plugáveis |
| `verificacao/servico.py` | verification | componente-novo | MEDIUM | Correção com limite de 3 ciclos |
| `interface_no_code/inbox.py` | ui-no-code | componente-novo | MEDIUM | Aprovar/Editar/Rejeitar |
| `interface_no_code/views.py`, `templates/` | ui-no-code | componente-novo | LOW | Designer, chat, inbox, billing hub |

## Diff conceitual por componente

- **multi-tenant-auth:** novo modelo de isolamento com manager de escopo obrigatório por tenant/departamento.
- **billing-byok:** novo roteamento dinâmico de LLM com fallback, Vault mock/dev, gatekeeper por status de plano.
- **agent-runtime:** novo grafo ReAct persistido, com pausa para aprovação e watchdog de custo/turnos.
- **context-pipeline:** novo pipeline de 5 camadas com compactor truncar→podar→sumarizar.
- **tools-mcp:** novo registry de ferramentas Pydantic e conector MCP (STDIO/SSE) gated por plano.
- **permissions-sandbox:** novo zero-trust com allowlist, path normalization (anti traversal) e egress filter.
- **memory-rag:** novo RAG lexical escopado por departamento, pronto para pgvector.
- **verification:** novos verificadores plugáveis com injeção de feedback de falha.
- **ui-no-code:** nova interface HTMX (designer, chat, inbox, billing hub) em templates Django.

## Preservadas

Feature greenfield, sem regras 🟢 pré-existentes do legado para preservar.

## Modificadas

Feature greenfield, sem regras 🟢 pré-existentes do legado para modificar ou remover.