# interface_no_code

> Interface principal: designer visual, chat do agente, inbox de aprovacoes, billing hub, orquestracao.

**Conecta com:** todos os apps (camada de apresentacao)

---

## Visao Geral

```
┌─────────────────────────────────────────────────────────────┐
│                    Interface No-Code                         │
│                                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │ Designer │ │   Chat   │ │  Inbox   │ │ Billing  │       │
│  │ (wizard) │ │ (agente) │ │(aprovac.)│ │  Hub     │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
│                                                              │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐       │
│  │Auditoria │ │Equipe    │ │Governanca│ │Conhecim. │       │
│  │          │ │ Digital  │ │          │ │  (RAG)   │       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘       │
└─────────────────────────────────────────────────────────────┘
```

---

## Equipe Digital (Gemeo Digital)

A **Equipe Digital** e a interface visual para gerenciar seu time de agentes de IA como se fosse uma empresa real.

### Navegacao
- **Sidebar** → **Equipe** → **Organograma**
- URL: `/equipe/`

### Funcionalidades

| Funcionalidade | Descricao |
|----------------|-----------|
| **Organograma Visual** | Arvore hierarquica da equipe (Empresa → Departamentos → Gestor → Operadores) |
| **Criacao de Colaborador** | Wizard guiado em 4 etapas (identificacao, ferramentas, conhecimento, modelo) |
| **Edicao de Colaborador** | Configuracoes completas (persona, tools, RAG, gates, modelo) |
| **Migracao** | Mover colaboradores entre departamentos |
| **Indicador de Execucao** | Cards pulsantes quando o colaborador esta ativo |

### Hierarquia

```
Empresa (Tenant)
  └── Departamento
        ├── Gestor (1 por dept)
        └── Operadores (N)
```

### Kit Harness

Todo colaborador criado via wizard nasce com o **Kit Harness** ativo:
- LLM-as-Judge (validacao de respostas)
- Correction Loop (correcao automatica)
- Compliance LGPD (rastreabilidade)
- Observabilidade (metricas)

**Manual completo:** [EQUIPE_DIGITAL.md](EQUIPE_DIGITAL.md)

---

## Rotas Principais

| Rota | Descricao |
|------|-----------|
| `/` | Home / Dashboard |
| `/chat/<agent_id>/` | Chat com agente |
| `/designer/` | Designer visual de agentes |
| `/wizard/<agent_id>/` | Wizard de criacao (10 secoes) |
| `/inbox/` | Inbox de aprovacoes |
| `/billing/` | Billing hub |
| `/orquestracao/` | Workflows multi-agente |
| `/governanca/` | Painel de governanca |
| `/conhecimento/` | Upload de documentos RAG |
| `/config/` | Configuracoes |
| `/tools-rest/` | CRUD de ferramentas REST |
| `/painel/` | Painel de metricas |

---

## Modelos

### ApprovalRequest

Requisicao de aprovacao humana para acao mutavel do agente.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `employee` | FK -> Employee | Funcionario |
| `action_description` | TextField | Descricao da acao |
| `proposed_payload` | JSONField | Payload proposto |
| `status` | Choice | PENDING / APPROVED / EDITED / REJECTED |
| `edited_payload` | JSONField | Payload editado (se EDITED) |
| `rejection_feedback` | TextField | Feedback de rejeicao |
| `decided_at` | DateTimeField | Data da decisao |

---

## Wizard de Criacao (10 Secoes)

```
1. Nome e Descricao
2. Persona e Objetivos
3. Skills (bancario, fiscal, juridico, etc.)
4. Tools (MCP ou REST)
5. Gates de Aprovacao
6. Modelo LLM (BYOK)
7. Hiperparametros
8. RAG (conhecimento)
9. Revisao
10. Publicar
```

---

## Fluxo de Aprovacao

```
Agente quer executar acao mutavel
        │
        ▼
Gate intercepta
        │
        ▼
ApprovalRequest criada (PENDING)
        │
        ▼
Funcionario recebe notificacao
        │
        ▼
┌───────┴───────┐
│ Aprova        │ Edita        │ Rejeita
│ (APPROVED)    │ (EDITED)     │ (REJECTED)
└───────┬───────┘──────┬───────┘──────┬──────
        │              │              │
        ▼              ▼              ▼
   Executa        Executa        Feedback
   payload        payload        ao agente
   original       editado
```

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | AgentTemplate, AgentSession, ApprovalRequest |
| billing_byok | Billing hub, configuracao de provedores |
| skills | Skill list, create, edit, compile |
| ferramentas | MCP Hub, Tools REST |
| auditoria | Dashboard de auditoria |
| a2a_hub | A2A Hub |
| mcp_hub | MCP Hub UI |
| rag | Upload de documentos |

---

## Testes

```powershell
uv run python -m pytest interface_no_code/tests/ -v
```
