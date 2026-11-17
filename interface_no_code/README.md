# interface_no_code

> Interface principal: designer visual, chat do agente, inbox de aprovacoes, billing hub, orquestracao e portal de direitos do titular (LGPD).

**Conecta com:** todos os apps (camada de apresentacao)

**Segurança e conformidade:**
- Portal LGPD em `/compresa/` (confirmação, exportação, correção, eliminação, portabilidade, DPIA)
- Aviso de dados sensíveis no input do chat
- Isolamento de tenant em todas as consultas
- CSRF protection em todos os forms
- Sessão HTTP-only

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

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e desbloqueia o designer, chat, inbox e billing hub.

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

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp`. O super admin acessa `/admin/` e `/super-admin/`; dados demo (`demo` / `admin123`, tenant "Empresa Demo") só em dev via `seed_demo`.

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

---

## Governança e Compliance

Este app expõe o portal de direitos do titular (LGPD Art. 18) em `/compresa/`:

| Funcionalidade | Rota | Descricao |
|----------------|------|-----------|
| Confirmação de tratamento | `/compresa/confirmar/` | Verificar se dados são processados |
| Exportação/Portabilidade | `/compresa/exportar/` | Exportar todos os dados (JSON) |
| Correção de dados | `/compresa/corrigir/` | Solicitar correção de dados pessoais |
| Eliminação de dados | `/compresa/eliminar/` | Eliminar todos os dados (irreversível) |
| DPIA (Relatório de Impacto) | `/compresa/dpia/` | Gerar DPIA (Art. 26 LGPD + Art. 8º PL 2338) |

Documentação de governança: [`docs/governanca/`](../docs/governanca/)

---

## Política de IA (canvas único)

O editor de Política de IA virou **uma sola página** com 10 seções, navegação por
scrollspy, pré-visualização do documento e barra sticky Salvar/Publicar — pensado para
leigos (linguagem simples, widgets HTML nativos, opções avançadas ao final).

| Item | Descricao |
|------|-----------|
| Rota | `/politica-ia/` (`interface_no_code:politica_ia_detalhe`) |
| Compatibilidade | `/politica-ia/etapa/<etapa>/` redireciona para o canvas |
| Views | `views_ia.py` — `PoliticaIADetalheView`, `PoliticaIAFluxoView` |
| Template | `templates/interface_no_code/politica_ia/canvas.html` |
| Serviço | `services/politica_ia.py` — `criar_rascunho`, `publicar`, `gerar_minuta`, validações |
| Regras | GET não cria rascunho; erros por seção redirecionam para `#secao-<slug>`; rascunho (`ativo=False`) só vira política na publicação |
| Gate | `middleware.py` — enquanto o tenant não publica (`ativo=True`), **toda** rota autenticada redireciona para `/politica-ia/` (a política é a página inicial); publicar libera e cai na home. Fora do gate: sem tenant (super admin da plataforma), anônimos, login/logout/health/static/media/admin |
| Testes | `tests/test_canvas_politica_ia.py` (8), `tests/test_gate_politica_ia.py` (8) |

Detalhes: [`docs/politica-ia-canvas-e-enforcement.md`](../docs/politica-ia-canvas-e-enforcement.md)
