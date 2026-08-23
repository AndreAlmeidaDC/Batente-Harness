# Data-Delta: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Projeto greenfield — não há modelo de dados legado. Todas as entidades abaixo são novas.

## 1. Resumo

🟡 Criação do modelo de dados completo do MVP a partir das specs SDD: 9 apps, entidades de multi-tenancy, billing/BYOK, runtime, contexto, ferramentas, permissões, memória, verificação e UI no-code.

## 2. Entidades novas

### multi_tenant
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| Tenant | id UUID, name, active_plan (FK PROTECT), plan_status, created_at | unique; plan_status ACTIVE/PAST_DUE/SUSPENDED/CANCELED |
| Department | id UUID, tenant FK, name, description | unique_together (tenant, name) |
| Employee | user OneToOne, department FK, is_department_admin | RBAC por nível |
| GovernanceLevel | id, tenant FK, name, permission_scope JSON | níveis customizados do super admin |

### billing_byok
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| BillingPlan | id UUID, name, price_monthly, max_departments, max_agents_per_dept, max_monthly_tokens, allow_custom_llm_provider, allow_external_mcp | |
| Tenant (extensões) | byok_enabled, byok_provider, byok_model_name, byok_api_key_vault_ref, byok_api_base_url, platform_api_key_vault_ref, max_monthly_budget, current_monthly_spend | campos no Tenant |
| Invoice | id UUID, tenant FK, billing_period_start/end, base_amount, usage_amount, total_amount, is_paid, paid_at | |

### agente_runtime
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| AgentTemplate | id UUID, department FK, name, persona_prompt, skill_markdown_file, is_active, created_by | |
| AgentSession | id UUID, agent_template FK, employee FK, status, current_turn, max_turns (15), budget_limit, accumulated_cost, state_data JSON, created_at | status RUNNING/WAITING_FOR_APPROVAL/COMPLETED/FAILED |
| SessionStep | id, session FK, turn, action, tool, status, cost, created_at | trilha de passos |

### contexto
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| ContextProfile | id, agent_template FK, provider, stable_hash, last_mount_ms | cache |
| CompactionEvent | id, session FK, level (truncate/prune/summarize), reason, tokens_saved | auditoria de compactação |

### ferramentas
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| McpServerConnector | id, department FK, name, transport_type (STDIO/SSE), command, args JSON, endpoint_url, is_active | |
| ToolCallLog | id, session FK, tool_name, args JSON, result_summary, status, duration_ms | |

### permissoes
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| SecurityEvent | id, session FK null, event_type, action, reason, severity | imutável |
| SandboxInstance | id, session FK, provider, instance_id, status, provisioned_at, destroyed_at | |

### memoria
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| EpisodicMemory | id, employee FK, key, value JSON, updated_at | |
| SemanticDocument | id, department FK, document_name, status | |
| SemanticDocumentChunk | id, document FK, department FK, content, vector_embedding JSON, source_reference | |
| RagQueryLog | id, session FK, query, results_count, duration_ms | |

### verificacao
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| VerificationResult | id, session FK, turn, artifact_type, artifact_ref, status, details JSON, correction_cycles | |

### interface_no_code
| Entidade | Campos principais | Observações |
|----------|-------------------|-------------|
| ApprovalRequest | id, session FK, employee FK, action_description, proposed_payload JSON, status, edited_payload JSON, rejection_feedback, decided_at | status PENDING/APPROVED/EDITED/REJECTED |
| AgentSkill | id, agent_template FK, skill_markdown, gates JSON, rationalizations JSON, checklists JSON | compilado do designer |

## 3. Migrações necessárias

🟡 Django migrations geradas na criação de cada app. Ordem: multi_tenant → billing_byok (depende de Tenant) → demais apps (dependem de AgentTemplate/AgentSession).

## 4. Índices e constraints

- 🟡 unique_together (tenant, name) em Department.
- 🟡 índice em AgentSession (employee, created_at) para listas de sessão.
- 🟡 índice em ApprovalRequest (employee, status) para o Inbox.
- 🟡 índice em SemanticDocumentChunk (department) para busca escopada.

## 5. Considerações LGPD

- 🟡 Dados pessoais de Employee tratados com minimização; consentimento registrado.
- 🟡 Documentos de memória com PII marcáveis como sensíveis.