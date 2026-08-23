# Requirements: Harness Base MVP

> Identificador: `001-harness-base-mvp`
> Data: `2026-08-19`
> Pasta da extração reversa: `_reversa_sdd/`
> Confidência: 🟢 CONFIRMADO, 🟡 INFERIDO, 🔴 LACUNA / DÚVIDA

## 1. Resumo executivo

🟡 Esta feature entrega o MVP da plataforma **Harness Base PME**: uma infraestrutura multi-tenant sobre Django onde PMEs (via consultoria do usuário) criam departamentos e funcionários não técnicos modelam e operam agentes de IA no-code, com execução em sandbox zero-trust, aprovação humana para ações críticas, faturamento recorrente por plano e roteamento BYOK. O MVP prioriza o funcionamento completo do ciclo "funcionário pede → agente executa em sandbox → ação crítica pede aprovação → funcionário decide → resultado auditado", mantendo a interface extremamente simples para o usuário não técnico e o back-end completo e seguro.

## 2. Contexto a partir das specs

| Fonte | Trecho relevante | Confidência |
|-------|------------------|-------------|
| `_reversa_sdd/prd.md#4` | Escopo (in): multi-tenancy, billing/BYOK, motor de agente, contexto, ferramentas/MCP, permissões/sandbox, memória, verificação, UI no-code | 🟡 |
| `_reversa_sdd/sdd/multi-tenant-auth.md#6` | RF-01 a RF-10: hierarquia Empresa→Departamento→Funcionário, RBAC, isolamento | 🟡 |
| `_reversa_sdd/sdd/billing-byok.md#6` | RF-01 a RF-10: planos, faturas, cotas, roteamento BYOK, Tenant Gatekeeper | 🟡 |
| `_reversa_sdd/sdd/agent-runtime.md#6` | RF-01 a RF-10: sessões, loop LangGraph, Anti-Runaway, orçamento | 🟡 |
| `_reversa_sdd/sdd/permissions-sandbox.md#6` | RF-01 a RF-10: allowlist, path validation, egress, sandbox descartável | 🟡 |
| `_reversa_sdd/sdd/ui-no-code.md#6` | RF-01 a RF-10: designer no-code, Inbox de aprovação, Billing Hub | 🟡 |
| `_reversa_sdd/ideation.md#Métricas` | 3 KPIs: agentes ativos, tarefas/mês, MRR | 🟡 |

## 3. Personas e cenários de uso

| Persona | Objetivo | Cenário-chave |
|---------|----------|---------------|
| super-admin | Governar tenant, planos e BYOK | Criar empresa, assinar plano Pro, ativar BYOK |
| supervisor-multiagente | Coordenar agentes do departamento | Criar agente no designer, revisar aprovações intermediárias |
| funcionario-subagente | Executar tarefas com um agente | Pedir tarefa em linguagem natural e aprovar ação crítica |

## 4. Regras de negócio novas ou alteradas

1. **RN-01:** O isolamento lógico multi-tenant é obrigatório: toda query escopa por tenant e departamento. 🟡
   - Origem: `_reversa_sdd/sdd/multi-tenant-auth.md#6`
   - Tipo: nova
2. **RN-02:** Ações mutáveis/destrutivas do agente exigem aprovação humana (Aprovar/Editar/Rejeitar) antes da execução. 🟡
   - Origem: `_reversa_sdd/sdd/permissions-sandbox.md#6`, `_reversa_sdd/sdd/ui-no-code.md#6`
   - Tipo: nova
3. **RN-03:** O roteamento de LLM é decidido por Tenant+BillingPlan a cada sessão: BYOK se habilitado, senão chaves da plataforma. 🟡
   - Origem: `_reversa_sdd/sdd/billing-byok.md#6`
   - Tipo: nova
4. **RN-04:** Tenants não-ACTIVE têm toda execução bloqueada no nível do ORM. 🟡
   - Origem: `_reversa_sdd/sdd/billing-byok.md#6`, `_reversa_sdd/prd.md#8`
   - Tipo: nova
5. **RN-05:** Segredos (chaves de API) nunca residem no contexto do agente nem no filesystem da sandbox — apenas referências de Vault injetadas no transporte. 🟡
   - Origem: `_reversa_sdd/sdd/permissions-sandbox.md#6`, `_reversa_sdd/prd.md#5`
   - Tipo: nova

## 5. Requisitos Funcionais

| ID | Requisito | Prioridade | Critério de aceite | Confidência |
|----|-----------|------------|--------------------|-------------|
| RF-01 | O sistema deve permitir criar um tenant com super admin máster | Must | Tenant criado; super admin loga e acessa o painel | 🟡 |
| RF-02 | O sistema deve permitir criar departamentos e nomear supervisores | Must | Departamento criado; supervisor acessa só o seu dept | 🟡 |
| RF-03 | O sistema deve permitir cadastrar funcionários vinculados a um departamento | Must | Funcionário acessa só agentes do seu dept | 🟡 |
| RF-04 | O sistema deve bloquear acesso cross-tenant e cross-department | Must | Requisição fora do escopo retorna 403 | 🟡 |
| RF-05 | O sistema deve permitir criar e editar planos com cotas | Must | Cotas refletem nos tenants vinculados | 🟡 |
| RF-06 | O sistema deve permitir configurar BYOK quando o plano permite | Must | Chave salva como ref de Vault; roteamento usa provedor privado | 🟡 |
| RF-07 | O sistema deve bloquear execução de tenants não-ACTIVE | Must | Sessão aborta no ORM | 🟡 |
| RF-08 | O sistema deve criar e executar sessões de agente de forma assíncrona | Must | Sessão roda em Celery com estado persistido | 🟡 |
| RF-09 | O sistema deve limitar turnos e orçamento por sessão e encerrar loops | Must | Sessão encerra ao exceder limite | 🟡 |
| RF-10 | O sistema deve interceptar toda ação mutável e validar permissões em código | Must | Ação fora da allowlist/path retorna BLOCKED | 🟡 |
| RF-11 | O sistema deve executar código do agente em sandbox descartável | Must | Sandbox provisionada e destruída por sessão | 🟡 |
| RF-12 | O sistema deve pausar o loop para aprovação em ações críticas | Must | Status WAITING_FOR_APPROVAL; notificação ao funcionário | 🟡 |
| RF-13 | O sistema deve permitir Aprovar/Editar/Rejeitar no Inbox | Must | Decisão retoma ou recalibra o loop; registrada em auditoria | 🟡 |
| RF-14 | O sistema deve permitir modelar agente por fluxo no-code compilando SKILL.md | Must | Agente criado sem código; SKILL.md gerado | 🟡 |
| RF-15 | O sistema deve exibir relatório de sessão (passos, custo, aprovações) | Must | Funcionário entende o que aconteceu | 🟡 |
| RF-16 | O sistema deve registrar auditoria de sessões, ações e decisões | Must | Trilha imutável com quem/quando/o quê | 🟡 |

## 6. Requisitos Não Funcionais

| Tipo | Requisito | Evidência ou justificativa | Confidência |
|------|-----------|----------------------------|-------------|
| Desempenho | Login P95 < 2s; interceptação < 100ms; overhead de contexto < 200ms | `_reversa_sdd/sdd/multi-tenant-auth.md#7`, `_reversa_sdd/sdd/permissions-sandbox.md#7` | 🟡 |
| Segurança | Zero-trust em código: allowlist, path validation, egress, secrets isolation | `_reversa_sdd/sdd/permissions-sandbox.md#7`, `_reversa_sdd/prd.md#5` | 🟡 |
| Segurança | Chaves nunca em contexto/sandbox; Vault references | `_reversa_sdd/sdd/billing-byok.md#7` | 🟡 |
| Observabilidade | Auditoria imutável de 100% das ações mutáveis e decisões | `_reversa_sdd/sdd/ui-no-code.md#7` | 🟡 |
| Conformidade | LGPD: tratamento de dados pessoais com base legal, consentimento e minimização | Entrevista expressa — cobertura LGPD | 🟡 |
| Rastreabilidade | Relatório por sessão com custo e decisões | `_reversa_sdd/sdd/agent-runtime.md#7` | 🟡 |

## 7. Critérios de Aceitação

```gherkin
Cenário: Funcionário conclui tarefa com aprovação
  Dado um tenant ACTIVE com um departamento e um agente ativo
  E um funcionário logado no departamento
  Quando o funcionário pede a tarefa em linguagem natural
  E o agente propõe uma ação mutável (ex: salvar arquivo final)
  Então o sistema pausa a sessão (WAITING_FOR_APPROVAL)
  E o funcionário aprova no Inbox
  E a sessão conclui e o relatório auditável é exibido

Cenário: Acesso cross-tenant bloqueado
  Dado um usuário do tenant A
  Quando ele tenta acessar recurso do tenant B
  Então o sistema retorna 403 e registra a tentativa

Cenário: Tenant inadimplente bloqueado
  Dado um tenant com plan_status = PAST_DUE
  Quando uma sessão de agente tenta iniciar
  Então o sistema aborta no ORM com mensagem de contato

Cenário: Path traversal bloqueado
  Dado uma sessão em execução
  Quando o agente propõe ler /workspace/../../.env
  Então o sistema bloqueia com PermissionError e audita a violação
```

## 8. Prioridade MoSCoW

| Item | MoSCoW | Justificativa |
|------|--------|---------------|
| RF-01 a RF-04 (multi-tenant/auth) | Must | Fundação de isolamento |
| RF-05 a RF-07 (billing/BYOK/gatekeeper) | Must | Modelo de negócio e segurança |
| RF-08 a RF-11 (runtime + sandbox) | Must | Núcleo do harness |
| RF-12 a RF-13 (aprovação humana) | Must | Confiança e transparência |
| RF-14 a RF-16 (no-code + auditoria) | Must | Adoção e rastreabilidade |
| RNF de desempenho | Should | Otimizável após MVP |
| Faturas automáticas por gateway (RF billing avançado) | Could | Gateway ainda não definido (OQ) |

## 9. Esclarecimentos

> Nenhuma sessão de dúvidas registrada ainda. Rode `/reversa-clarify` quando houver `[DÚVIDA]` pendente.

## 10. Lacunas

- 🔴 [DÚVIDA] Stack do front-end no-code: Django Templates + HTMX vs SPA integrada (`_reversa_sdd/sdd/ui-no-code.md#OQ-01`).
- 🔴 [DÚVIDA] Provedor de Vault definitivo para armazenamento de chaves BYOK (`_reversa_sdd/sdd/billing-byok.md#OQ-03`).
- 🔴 [DÚVIDA] Provedor de sandbox de produção (E2B vs Daytona) e allowlist de comandos do MVP (`_reversa_sdd/sdd/permissions-sandbox.md#OQ-01/OQ-02`).

## 11. Histórico de alterações

| Data | Alteração | Autor |
|------|-----------|-------|
| 2026-08-19 | Versão inicial gerada por `/reversa-requirements` (modo expresso greenfield) | reversa |