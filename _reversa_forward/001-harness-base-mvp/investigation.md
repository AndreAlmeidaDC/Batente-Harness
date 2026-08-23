# Investigation: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Contexto: pesquisa de fundo do `/reversa-plan`, greenfield.

## 1. Objetivo da investigação

🟡 Validar a stack e os padrões adotados para o MVP antes de detalhar ações: Django + LangGraph + Celery + MCP + sandbox Docker/E2B + HTMX.

## 2. Alternativas avaliadas

| Decisão | Alternativas | Veredito | Fonte/raciocínio |
|---------|--------------|----------|------------------|
| Orquestração do agente | LangGraph vs orquestração manual vs CrewAI | LangGraph | PRD exige grafos de estado duráveis; CrewAI Enterprise é alternativa citada pelo usuário mas não no-code para não técnicos |
| Execução assíncrona | Celery vs AsyncIO vs RQ | Celery | Padrão Django maduro, retry, escala; já no ecossistema |
| UI | Django Templates+HTMX vs SPA (React/Vue) | HTMX | Coesão com Django; simplicidade; usuário pede interface muito simples |
| Sandbox | Docker (dev) vs E2B vs Daytona | Docker dev + E2B prod (flag) | Zero-trust descartável; PRD especifica |
| Vetorial | pgvector vs ChromaDB vs coluna JSON | coluna JSON no MVP; pgvector como evolução | Simplicidade inicial; OQ-01 memory-rag |
| Vault | HashiCorp vs AWS Secrets Manager vs mock | adaptador configurável | OQ-03 billing-byok; flexibilidade |
| Roteamento BYOK | decidir por sessão vs cache estático | por sessão (cache de config) | Migração em tempo real sem reinício |

## 3. Padrões aplicáveis

- 🟡 Service Layer por app (services.py) para manter baixo acoplamento entre apps.
- 🟡 QuerySet manager de escopo multi-tenant (TenantScopedManager) para isolamento obrigatório.
- 🟡 Registry pattern: serializadores de contexto por provedor, verificadores por tipo de artefato, provedores de Vault/sandbox.
- 🟡 Celery task por sessão com retry e idempotência (aprovação).
- 🟡 Feature flags para sandbox provider e billing_enabled.

## 4. Referências externas

- 🟡 PRD V2 (fonte principal): seções 1.2, 2, 3, 4, 5.
- 🟡 Specs SDD em `_reversa_sdd/sdd/`: multi-tenant-auth, billing-byok, agent-runtime, context-pipeline, tools-mcp, permissions-sandbox, memory-rag, verification, ui-no-code.

## 5. Riscos de pesquisa

- 🟡 Contratos de custo de E2B/Daytona ainda não cotados (OQ).
- 🟡 Capacidades exatas do LangGraph com Celery a validar num spike inicial.

## 6. Conclusão

🟡 A stack do PRD é viável e coerente. O MVP deve começar com um spike do loop LangGraph em Celery + sandbox Docker para reduzir o maior risco técnico (D-02/D-03/D-04).