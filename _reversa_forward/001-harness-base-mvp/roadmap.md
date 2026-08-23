# Roadmap: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Requirements: `_reversa_forward/001-harness-base-mvp/requirements.md`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA

## 1. Resumo da abordagem

🟡 O MVP será construído como projeto Django novo (greenfield), organizado em apps de alta coesão e baixo acoplamento seguindo as 9 specs SDD geradas. A arquitetura física: um projeto Django `harness_base_pme` com apps `multi_tenant`, `billing_byok`, `agente_runtime`, `contexto`, `ferramentas`, `permissoes`, `memoria`, `verificacao` e `interface_no_code`. PostgreSQL como banco, Celery+Redis para filas, LangGraph para o grafo do agente, Docker para sandbox em dev. A interface usa templates Django + HTMX (premissa 🟡, ver Premissas) para manter o ecossistema Django. O código, nomes, funções e arquivos em pt-br, com docstrings. Ordem de implementação: camada de fundação (multi_tenant, billing_byok) → núcleo (agente_runtime, contexto, ferramentas, permissoes) → qualidade (memoria, verificacao) → interface (interface_no_code).

## 2. Princípios aplicados

| Princípio | Como a feature se relaciona | Status |
|-----------|------------------------------|--------|
| Código impõe, prompt sugere | Permissões e segurança em código determinístico (app `permissoes`), nunca no prompt | respeita |
| Alta coesão, baixo acoplamento | 9 apps especializados com contratos claros via services | respeita |
| Zero-trust sandbox | Toda execução do agente em sandbox descartável (Docker dev / E2B prod) | respeita |
| FinOps & roteamento dinâmico | Orçamento por sessão + roteador BYOK/plataforma por tenant+plano | respeita |
| Aprovação humana | Inbox Aprovar/Editar/Rejeitar para ações mutáveis críticas | respeita |
| Nomes/docstrings em pt-br | Convenção de código obrigatória em todos os apps | respeita |

## 3. Decisões técnicas

| ID | Decisão | Justificativa | Alternativas descartadas | Confidência |
|----|---------|----------------|--------------------------|-------------|
| D-01 | Projeto Django único com apps especializados | Ecossistema Django inegociável; isolamento lógico multi-tenant via ORM manager | Microserviços; monólito sem apps | 🟢 |
| D-02 | LangGraph para o loop do agente | Estado durável, grafo explícito, ecossistema maduro; PRD exige | Orquestração manual | 🟡 |
| D-03 | Celery+Redis para execução assíncrona | Fila durável, retry, escala horizontal; padrão Django | AsyncIO puro | 🟡 |
| D-04 | Docker como sandbox no dev; E2B/Daytona como opção de prod | Zero-trust descartável; PRD especifica | Execução no host (rejeitada por segurança) | 🟡 |
| D-05 | Templates Django + HTMX para a UI no-code | Mantém coesão com ecossistema Django; simplicidade | SPA React/Vue separada | 🟡 |
| D-06 | Chaves de API como referências de Vault | Matriz de risco exige secrets isolation | Criptografia simétrica no banco | 🟡 |
| D-07 | Validação de path com resolve + is_relative_to | Anti path-traversal determinístico | Validação por string | 🟢 |
| D-08 | Allowlist de comandos na sandbox | Segurança determinística | Blocklist | 🟢 |

## 4. Premissas

| Premissa | Origem (`requirements.md` seção) | Risco se errada |
|----------|----------------------------------|-----------------|
| Front-end no-code com Templates Django + HTMX (não SPA) | 10. Lacunas (ui-no-code OQ-01) | Retrabalho se surgir necessidade de SPA pesada |
| Vault: prover adaptador configurável (HashiCorp Vault para prod, mock local para dev) | 10. Lacunas (billing-byok OQ-03) | Migração de provedor exige adaptador |
| Sandbox de produção: E2B primeiro (API madura), Daytona como alternativa; allowlist MVP: pytest, ruff, git | 10. Lacunas (permissions-sandbox OQ-01/OQ-02) | Custo/contrato diferente do esperado |

## 5. Delta arquitetural

| Componente | Arquivo de origem no legado | Tipo de mudança | Resumo |
|------------|------------------------------|-----------------|--------|
| (greenfield — sem legado) | `_reversa_sdd/prd.md#4` | componente-novo | Criação dos 9 apps a partir das specs SDD |

## 6. Delta no modelo de dados

- Resumo das mudanças: criação do modelo multi-tenant (Tenant, Department, Employee, GovernanceLevel), billing (BillingPlan, Invoice), runtime (AgentTemplate, AgentSession, SessionStep), memória (EpisodicMemory, SemanticDocument, SemanticDocumentChunk), permissões (SecurityEvent, SandboxInstance), verificação (VerificationResult), UI (ApprovalRequest, AgentSkill), ferramentas (McpServerConnector, ToolCallLog), contexto (ContextProfile, CompactionEvent).
- Detalhe completo em: `_reversa_forward/001-harness-base-mvp/data-delta.md`

## 7. Delta de contratos externos

| Contrato | Tipo | Arquivo de detalhe |
|----------|------|--------------------|
| Provedores de LLM (OpenAI, Anthropic, DeepSeek, Azure, Ollama) | HTTP | `_reversa_forward/001-harness-base-mvp/interfaces/provedores-llm.md` |
| MCP (STDIO/SSE) | processo/HTTP | `_reversa_forward/001-harness-base-mvp/interfaces/mcp.md` |
| Vault (chaves BYOK) | HTTP | `_reversa_forward/001-harness-base-mvp/interfaces/vault.md` |
| Sandbox (Docker/E2B) | API/CLI | `_reversa_forward/001-harness-base-mvp/interfaces/sandbox.md` |

## 8. Plano de migração

n/a — projeto greenfield, sem dados legados a migrar. A ordem de criação dos apps segue dependências (fundação → núcleo → qualidade → interface).

## 9. Riscos e mitigações

| Risco | Impacto | Probabilidade | Mitigação |
|-------|---------|---------------|-----------|
| Integração LangGraph complexa | médio | média | Provar loop mínimo cedo; spec agent-runtime guia |
| Sandbox com custo de infra (E2B) | médio | média | Docker no dev; feature flag de provedor |
| Segurança imperfeita no MVP | alto | média | Allowlist, path validation, egress, Vault desde o início |
| UI no-code difícil de usar | alto | média | Testes com personas; fluxos guiados |

## 10. Critério de pronto

- [ ] Todas as ações do `actions.md` marcadas `[X]`
- [ ] `cross-check.md` (se executado) sem CRITICAL nem HIGH
- [ ] `regression-watch.md` gerado
- [ ] Re-extração reversa executada e sem regressão vermelha (recomendado, não obrigatório)

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-19 | Versão inicial gerada por `/reversa-plan` (greenfield) | reversa |