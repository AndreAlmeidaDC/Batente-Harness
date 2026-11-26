# agente_runtime

> Coracao da plataforma: templates de agente, sessoes de execucao, ReAct loop, workflows e agendamento. Inclui live_status para rastreamento de cada etapa do ciclo ReAct.

**Conecta com:** todos os apps de execucao (skills, ferramentas, contexto, rag, permissoes, verificacao)

**Segurança e governança:**
- Isolamento de tenant em todas as sessões (testes de vazamento probados como falha)
- Live status com steps de cada etapa do ciclo ReAct (input, guardrails, RAG, LLM, tool, gate, output)
- Trilha de auditoria imutável (AgentTraceEvent)
- Classificação de risco de agentes (BAIXO/MÉDIO/ALTO)

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e é necessário para operar agentes, sessões e agendamentos.

```bash
# dev / local
uv run python manage.py migrate
uv run python manage.py createsuperuser

# modo full / produção (Docker)
docker compose up -d postgres
docker compose run --rm migrate
docker compose run --rm app python manage.py createsuperuser
docker compose up -d app celery celery-beat
```

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`.

## Visao Geral

```
┌─────────────────────────────────────────────────────────────┐
│                      AgentTemplate                           │
│              (blueprint do agente no wizard)                 │
├─────────────────────────────────────────────────────────────┤
│  persona_prompt · objetivos · tools · gates · model_config  │
└──────────────────────────┬──────────────────────────────────┘
                           │
                    ┌──────▼──────┐
                    │ AgentSession│
                    │ (execucao)  │
                    └──────┬──────┘
                           │
         ┌─────────────────┼─────────────────┐
         ▼                 ▼                 ▼
   ┌──────────┐     ┌──────────┐      ┌──────────┐
   │ ReAct    │     │ SessionStep│    │ TraceEvent│
   │ Loop     │     │ (passo)   │    │ (audit)   │
   └──────────┘     └──────────┘      └──────────┘
```

---

## Modelos

### AgentTemplate

Template do agente criado pelo supervisor no wizard.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `department` | FK -> Department | Departamento |
| `name` | CharField | Nome do agente |
| `role` | CharField | Funcao do agente |
| `objetivos` | TextField | Objetivos do agente |
| `employee` | FK -> Employee | Dono do agente |
| `modo` | Choice | chat / executor |
| `mcp_servers` | M2M -> McpServerConnector | Servidores MCP |
| `plugins` | M2M -> Plugin | Plugins ativados |
| `persona_prompt` | TextField | Persona do agente |
| `blueprint` | JSONField | Blueprint compilado |
| `tool_allowlist` | JSONField | Tools permitidas |
| `rag_camadas` | JSONField | Camadas RAG |
| `model_config` | FK -> TenantModelConfig | Modelo LLM |
| `life_status` | Choice | RASCUNHO / PRONTO / ATIVO / PAUSADO / DESATIVADO |
| `temperature` | FloatField | Temperatura LLM |
| `max_tokens` | PositiveInt | Maximo de tokens |

### AgentSession

Sessao de execucao de um agente com um funcionario.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `agent_template` | FK -> AgentTemplate | Agente |
| `employee` | FK -> Employee | Funcionario |
| `status` | Choice | RUNNING / WAITING_FOR_APPROVAL / COMPLETED / FAILED |
| `current_turn` | PositiveInt | Turno atual |
| `max_turns` | PositiveInt | Teto absoluto de turnos (segurança contra loop infinito; default 600). Não é mais o orçamento por input. |
| `limite_aviso_turnos` | PositiveInt (null) | Aviso não-bloqueante de turnos por input. Quantos turnos um único input do usuário pode consumir antes de avisar o humano ("continuar ou reformular?"). Null = sem trava, começa sem limite por input. Configurado pelo admin no template (`spec_json.limites.limite_aviso_turnos`) ou na sessão. |
| `budget_limit` | Decimal | Limite de orcamento |
| `accumulated_cost` | Decimal | Custo acumulado |
| `state_data` | JSONField | Estado do ReAct loop |
| `parent` | FK -> self | Sessao pai (sub-sessoes) |
| `usou_cache` | BooleanField | Se usou cache LLM |

### SessionStep

Passo individual dentro de uma sessao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `turn` | PositiveInt | Turno |
| `action` | CharField | Acao executada |
| `tool` | CharField | Ferramenta utilizada |
| `cost` | Decimal | Custo do passo |

### AgentTraceEvent

Evento de auditoria do grafo de execucao.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `turn` | PositiveInt | Turno |
| `tipo` | Choice | no / llm / tool / mcp / gate / aprovacao / verificacao |
| `no` | CharField | No do grafo |
| `detalhe` | JSONField | Detalhes do evento |
| `custo` | Decimal | Custo |
| `duracao_ms` | PositiveInt | Duracao em milissegundos |

### CustoRecurso

Medicao de custo por recurso.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `recurso` | Choice | llm / tool / mcp / api / duckdb / sandbox / storage |
| `provedor` | CharField | Provedor (ex: openai) |
| `modelo` | CharField | Modelo (ex: gpt-4o) |
| `quantidade` | Decimal | Quantidade consumida |
| `custo` | Decimal | Custo em USD |
| `cache_hit` | BooleanField | Se foi cache |

### Agendamento

Tarefa agendada que dispara sessoes automaticamente.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `agent_template` | FK -> AgentTemplate | Agente |
| `nome` | CharField | Nome da rotina |
| `gatilho_tipo` | Choice | CRON / EMAIL / WEBHOOK / MANUAL |
| `dias_semana` | CharField | Dias da semana |
| `hora` | TimeField | Hora |
| `prompt` | TextField | Prompt de ativacao |
| `is_active` | BooleanField | Ativo |
| `next_run_at` | DateTimeField | Proxima execucao |

### AgentWorkflow

Workflow multi-agente com sequencia de agentes.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `nome` | CharField | Nome do workflow |
| `descricao` | TextField | Descricao |
| `created_by` | FK -> Employee | Criador |
| `versao` | PositiveInt | Versao |

### WorkflowAgent

Agente dentro de um workflow.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `workflow` | FK -> AgentWorkflow | Workflow pai |
| `template` | FK -> AgentTemplate | Agente |
| `ordem` | PositiveInt | Ordem de execucao |
| `papel` | CharField | Papel no workflow |
| `config` | JSONField | Configuracao adicional |

---

## ReAct Loop

O loop de execucao segue o padrao ReAct (Reasoning + Acting):

```
┌─────────────────────────────────────────────┐
│                 ReAct Loop                   │
│                                             │
│  ┌─────┐    ┌──────┐    ┌──────┐    ┌────┐ │
│  │ LLM │───▶│ Gate │───▶│ Tool │───▶│Ver.│ │
│  └──┬──┘    └──┬───┘    └──┬───┘    └──┬─┘ │
│     │          │           │           │    │
│     └──────────┴───────────┴───────────┘    │
│                    loop                     │
└─────────────────────────────────────────────┘
```

1. **LLM** decide a proxima acao
2. **Gate** verifica se a acao e permitida
3. **Tool** executa a ferramenta (MCP, REST, deterministica)
4. **Verificacao** valida o artefato gerado
5. **Controle de turnos:** repete até atingir o objetivo, ou (a) emite **aviso não-bloqueante por input** quando `limite_aviso_turnos` é atingido ("continuar ou reformular?", pausável), ou (b) atinge o **teto absoluto** `max_turns` (rede de segurança contra loop infinito).

### Guardrails de Política de IA (fail-closed)

Antes do LLM e de cada tool, o ciclo aplica os guardrails de
`grafo/politica_guardrails.py` com a política do tenant injetada no
`state_data` (`runtime_react.py` → campo `politica_ia`, declarado no schema
`EstadoReact` — o LangGraph descarta chaves não declaradas):

- `AgenteNode` → `verificar_provedor_llm`: sem política ativa ou provedor fora
  da whitelist ⇒ sessão `FAILED` antes de construir o modelo.
- `FerramentaNode` → `verificar_tool`: tool bloqueada com
  `Execução bloqueada: <motivo>` e auditoria.
- Guardrails de domínio: `verificar_a2a` (bridge), `verificar_plugin`
  (`plugin/views.py`), `verificar_skill` (`skills/views.py`).

Sem política ativa para o tenant, **tudo é bloqueado** (fail-closed).
Detalhes: [`docs/politica-ia-canvas-e-enforcement.md`](../docs/politica-ia-canvas-e-enforcement.md)

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| multi_tenant | Department -> AgentTemplate, Employee -> Session |
| billing_byok | TenantModelConfig -> AgentTemplate.model_config |
| skills | AgentSkill -> AgentTemplate |
| ferramentas | McpServerConnector -> AgentTemplate.mcp_servers |
| contexto | AgentTemplate -> ContextProfile |
| rag | AgentTemplate -> RagDocumento |
| permissoes | Session -> SecurityEvent, SandboxInstance |
| verificacao | Session -> VerificationResult |
| auditoria | Session -> SessionIO, TraceEvent |
| interface_no_code | Session -> ApprovalRequest |

---

## Testes

```powershell
uv run python -m pytest agente_runtime/tests/ -v
```
