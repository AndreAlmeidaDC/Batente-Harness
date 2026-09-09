# Harness Base PME

> Plataforma multi-tenant de agentes de IA no-code para PMEs brasileiras.

**v0.2.0** | Python 3.13+ | Django 5.x | LangGraph | ChromaDB + Neo4j

---

```
┌──────────────────────────────────────────────────────────────┐
│                    INTERFACE NO-CODE                          │
│        Designer · Chat · Aprovacoes · Billing · Auditoria    │
└──────────────────────────┬───────────────────────────────────┘
                           │
┌──────────────────────────▼───────────────────────────────────┐
│                     AGENTE RUNTIME                            │
│      Templates · Sessoes · ReAct Loop · Workflows · Gates   │
└───┬──────────┬───────────┬───────────┬──────────┬────────────┘
    │          │           │           │          │
┌───▼───┐ ┌───▼─────┐ ┌───▼────┐ ┌───▼────┐ ┌───▼──────────┐
│contexto│ │ skills  │ │ferram. │ │verif.  │ │ permissoes   │
│5 camadas│ │compilad.│ │MCP+REST│ │artefato│ │ sandbox+RBAC │
└───┬───┘ └───┬─────┘ └───┬────┘ └───┬────┘ └──────────────┘
    │         │            │          │
┌───▼─────────▼────────────▼──────────▼──────────────────────┐
│                   CONHECIMENTO & LLM                         │
│    rag (ChromaDB+Neo4j)  │  billing_byok (17 providers)    │
│    memoria (episodica)   │  a2a_hub (agent-to-agent)       │
└──────────────────────────────────────────────────────────────┘
```

---

## Sumario

- [Visao Geral](#visao-geral)
- [Apps do Harness](#apps-do-harness)
- [Instalacao Rapida](#instalacao-rapida)
- [Variaveis de Ambiente](#variaveis-de-ambiente)
- [Primeiros Passos](#primeiros-passos)
- [Stack Tecnico](#stack-tecnico)
- [Comandos Uteis](#comandos-uteis)

---

## Visao Geral

O **Harness Base PME** permite que funcionarios comuns criem e operem agentes de IA sem saber de engenharia de prompt ou infraestrutura. O sistema e:

- **Multi-tenant** — cada empresa tem seu espaco isolado
- **No-code** — wizard visual de 10 secoes para criar agentes
- **Seguro** — chaves nunca em claro, sandbox, RBAC, auditavel
- **Auditavel** — trilha completa de decisoes, custos e conformidade LGPD
- **Recorrente** — billing por uso, BYOK (Bring Your Own Key)

### Como Funciona

```
Supervisor cria agente no Wizard
        │
        ▼
Define persona, objetivos, tools, gates
        │
        ▼
Funcionario interage via Chat
        │
        ▼
ReAct Loop: LLM → Gate → Tool → Verificacao → Resposta
        │
        ▼
Sessao registrada + custo rastreado + auditoria
```

### Observabilidade e Compliance

O runtime e a camada de auditoria foram reforçados para atender a um padrão maior de rastreabilidade operacional:

- Logs estruturados em JSON com campos padronizados de tenant, departamento, sessão, agente, tool, custo e status
- Validação e mascaramento de CPF e outros dados sensíveis em prompts, metadados e traces antigos
- Retenção e anonimização automatizadas para LGPD / PL 2338, com exportação auditável e rastreio por sessão
- Testes de regressão cobrindo o comportamento crítico de logs e privacidade

---

## Apps do Harness

| App | Descricao | Docs |
|-----|-----------|------|
| **multi_tenant** | Tenants, departamentos, funcionarios, governanca | [multi_tenant/README.md](multi_tenant/README.md) |
| **billing_byok** | Planos, faturas, BYOK, 17 provedores LLM, Vault | [billing_byok/README.md](billing_byok/README.md) |
| **agente_runtime** | Templates, sessoes, ReAct loop, workflows, agendamento | [agente_runtime/README.md](agente_runtime/README.md) |
| **skills** | Catalogo reutilizavel, compilacao, versionamento, bundles | [skills/README.md](skills/README.md) |
| **ferramentas** | MCP connectors, REST tools, ToolBus, logs de chamada | [ferramentas/README.md](ferramentas/README.md) |
| **mcp_hub** | Marketplace MCP com 42 presets (incl. 3 verticais BR) | [mcp_hub/README.md](mcp_hub/README.md) |
| **rag** | Motor GraphHibrido (ChromaDB + Neo4j + Geracao) | [rag/README.md](rag/README.md) |
| **memoria** | Memoria episodica e RAG lexical escopado | [memoria/README.md](memoria/README.md) |
| **contexto** | Pipeline de contexto em 5 camadas + compactacao | [contexto/README.md](contexto/README.md) |
| **a2a_hub** | Protocolo Agent-to-Agent, delegacao entre agentes | [a2a_hub/README.md](a2a_hub/README.md) |
| **interface_no_code** | Designer, chat, inbox, billing hub, orquestracao | [interface_no_code/README.md](interface_no_code/README.md) |
| **auditoria** | Dashboard, timeline, grafo, score de conformidade | [auditoria/README.md](auditoria/README.md) |
| **permissoes** | Sandbox, eventos de seguranca, RBAC | [permissoes/README.md](permissoes/README.md) |
| **verificacao** | Verificacao de artefatos (pass/fail + correcao) | [verificacao/README.md](verificacao/README.md) |
| **plugin** | Sistema de plugins compativel Claude Code | [plugin/README.md](plugin/README.md) |
| **observabilidade** | OTEL, compliance, evals, metrics, dashboard | [observabilidade/README.md](observabilidade/README.md) |
| **super_admin** | Gerenciamento de tenants e super users | [super_admin/README.md](super_admin/README.md) |

---

## Instalacao Rapida

### Pre-requisitos

- Python **3.13+**
- [uv](https://docs.astral.sh/uv/) (gerenciador de pacotes)
- Docker (opcional — para PostgreSQL, Neo4j, Redis)

### Passo a passo

```powershell
# 1. Clonar o repositorio
git clone https://github.com/nex2u-iagen/harness-pme.git
cd harness-pme

# 2. Instalar dependencias
uv sync

# 3. Criar arquivo de ambiente
Copy-Item .env.example .env

# 4. Aplicar migrations
uv run python manage.py migrate

# 5. Criar usuario administrador
uv run python manage.py createsuperuser

# 6. (Opcional) Dados demo
uv run python manage.py seed_demo
uv run python manage.py seed_mcp_presets
uv run python manage.py seed_system_skills

# 7. Iniciar servidor
uv run python manage.py runserver 127.0.0.1:8000
```

### Acessar

| URL | Descricao |
|-----|-----------|
| `http://127.0.0.1:8000/` | Designer / Chat |
| `http://127.0.0.1:8000/admin/` | Django Admin |
| `http://127.0.0.1:8000/super-admin/` | Super Admin Portal |

**Credenciais demo:** `demo` / `admin123`

---

## Variaveis de Ambiente

Copie `.env.example` para `.env` e ajuste:

| Variavel | Padrao | Descricao |
|----------|--------|-----------|
| `DJANGO_SECRET_KEY` | `troque-por-uma-chave-secreta-forte` | Chave secreta do Django |
| `DJANGO_DEBUG` | `True` | `False` em producao |
| `DATABASE_URL` | `sqlite:///db.sqlite3` | PostgreSQL ou SQLite |
| `REDIS_URL` | `redis://localhost:6379/0` | Broker do Celery |
| `VAULT_MODE` | `mock` | `hashicorp` em producao |
| `NEO4J_URI` | `neo4j://localhost:7687` | Grafo de conhecimento |
| `NEO4J_USERNAME` | `neo4j` | Usuario Neo4j |
| `NEO4J_PASSWORD` | `""` | Senha Neo4j |
| `CHROMA_DB_PATH` | `data/chroma_db` | Base vetorial local |
| `HARNESS_DEFAULT_PROVIDER` | `openai` | Provedor LLM padrao |
| `HARNESS_DEFAULT_MODEL` | `gpt-4o-mini` | Modelo LLM padrao |
| `OTEL_HABILITADO` | `False` | OpenTelemetry |
| `PHOENIX_HABILITADO` | `False` | Arize Phoenix |

---

## Primeiros Passos

### 1. Criar um Agente

1. Acesse `http://127.0.0.1:8000/`
2. Clique em **"Criar Agente"**
3. Preencha as 10 secoes do wizard:
   - Nome e descricao
   - Persona e objetivos
   - Skills (bancario, fiscal, juridico, etc.)
   - Tools (MCP ou REST)
   - Gates de aprovacao
   - Modelo LLM (BYOK)
4. Salve e teste no Chat

### 2. Configurar MCP (Opcional)

1. Acesse `http://127.0.0.1:8000/mcp/`
2. Escolha um preset (42 disponiveis)
3. Configure a chave de API
4. Ative para o departamento

### 3. Monitorar

1. Acesse `http://127.0.0.1:8000/auditoria/`
2. Veja o dashboard de conformidade
3. Exporte relatorios CSV/JSON

---

## Stack Tecnico

| Camada | Tecnologia |
|--------|-----------|
| **Runtime** | Python 3.13+, Django 5.x |
| **Orquestracao** | LangGraph (ReAct loop) |
| **Banco relacional** | PostgreSQL (prod) ou SQLite (dev) |
| **Vetorial** | ChromaDB + fastembed ONNX |
| **Grafo** | Neo4j 5.x |
| **Fila** | Redis + Celery |
| **LLM** | 17 provedores (OpenAI, Anthropic, Google, etc.) |
| **Ferramentas** | MCP (42 presets) + REST tools |
| **Observabilidade** | OpenTelemetry + Arize Phoenix + logs JSON |
| **Compliance** | LGPD + PL 2338/2023 + anonimização automatizada |

---

## Melhorias Recentes de Operacao

- Logs estruturados em JSON para auditoria de sessão e ferramentas
- Protecao de CPF / PII em prompts e metadados de rastreio
- Runtime de agente validado para gates de aprovacao, tool calls e auditoria
- Ambiente local ajustado para instalação editável via setuptools explícito
- Sidebar mobile e navegação base funcional em toda a interface autenticada
- Inbox de aprovacoes com edição do payload antes da execucao
- Escalonamento de aprovacao por risco e nivel de governanca do aprovador
- Painel executivo por departamento/recurso com agregacao de risco e fila

---

## Revisao Consolidada do Backlog

### Concluido nesta fase

| Bloco | Status | Evidencia |
|--------|--------|-----------|
| Sidebar e layout base | ✅ | Mobile drawer, navegação consistente, telas base renderizando |
| UX sequencial da evolução | ✅ | Fluxo visual de melhorias e marcos de progresso |
| Painel executivo | ✅ | Agregação por departamento e recurso com pendências e risco |
| Governança de aprovação | ✅ | Regras por risco e nível de governança do aprovador |
| Payload editável antes da aprovação | ✅ | Formulário no inbox com preview e ajuste do JSON |
| Testes de regressão | ✅ | Suites de multi_tenant, auditoria e interface verdes |

### Backlog restante e prioridade

| Prioridade | Item | Status |
|------------|------|--------|
| Alta | Validação MCP + conexão real | Em aberto |
| Alta | Configuração consolidada e links de sidebar (se ainda não houver nav funcional) | Em aberto |
| Média | DeepSeek plugin bridge e compatibilidade de plugins | Em aberto |
| Média | Endpoints de observabilidade self-hosted e dashboards de métricas | Em aberto |
| Baixa | Expansão de blueprints e kits especiais | Em aberto |

> O sistema está funcional para a fase operacional atual: governança, fila de aprovação, visibilidade executiva e regressão validada. As pendências restantes continuam focadas em expansão de capacidades e conexões externas, não em correções de base.

---

## Comandos Uteis

```powershell
# Testes
uv run python -m pytest --tb=short

# Migrations
uv run python manage.py makemigrations
uv run python manage.py migrate

# Runserver
uv run python manage.py runserver 127.0.0.1:8000

# Shell Django
uv run python manage.py shell

# Seeds
uv run python manage.py seed_demo
uv run python manage.py seed_mcp_presets
uv run python manage.py seed_system_skills

# Compliance (agendar diariamente)
uv run python manage.py compliance_run

# Celery worker (producao)
uv run python -m celery -A harness_base_pme worker -l info
```

---

## Estrutura de Pastas

```
harness_base_pme/
├── multi_tenant/              # tenants, departamentos, funcionarios
├── billing_byok/              # planos, faturas, BYOK, roteador LLM
│   └── services/              #   gatekeeper, roteador, vault, cache
├── agente_runtime/            # templates, sessoes, grafo ReAct
│   ├── grafo/                 #   runtime, react_loop, checkpointer
│   ├── especificacao/         #   spec parsing
│   └── seguranca/             #   anti_runaway, observador_custo
├── skills/                    # skills reutilizaveis, creator, analyzer
├── ferramentas/               # MCP, ToolBus, REST tools
├── mcp_hub/                   # marketplace MCP, presets, ativacao
├── rag/                       # motor GraphHibrido (ChromaDB + Neo4j)
├── memoria/                   # memoria episodica e RAG lexical
├── contexto/                  # pipeline de contexto e compactacao
├── a2a_hub/                   # Agent-to-Agent protocol
├── interface_no_code/         # designer no-code, chat, inbox
├── auditoria/                 # dashboard de auditoria, timeline, score
├── permissoes/                # sandbox, RBAC, eventos de seguranca
├── verificacao/               # verificacao de artefatos
├── plugin/                    # sistema de plugins
├── observabilidade/           # OTEL, compliance, evals, metrics
├── super_admin/               # gerenciamento de tenants
├── harness_base_pme/          # nucleo Django (settings, urls, celery)
├── docs/                      # documentacao adicional
├── docker-compose.yml         # Neo4j + Phoenix
├── pyproject.toml             # dependencias (uv)
└── .env.example               # template de variaveis
```

---

## Documentacao Adicional

- [docs/compliance.md](docs/compliance.md) — conformidade LGPD + PL 2338/2023
- [docs/observabilidade.md](docs/observabilidade.md) — arquitetura de observabilidade
- [plugin/README.md](plugin/README.md) — sistema de plugins
- [prd-harness-base-v2.md](prd-harness-base-v2.md) — Product Requirements Document

---

**Estado atual:** 16 apps | 174+ testes | 17 provedores LLM | 42 presets MCP | Feature 007 em progresso
