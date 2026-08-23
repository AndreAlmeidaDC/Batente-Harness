# Harness Base PME

> Plataforma Agent Harness Multi-Tenant — PMEs criam agentes de IA no-code seguros, determinísticos, com faturamento recorrente e BYOK (Bring Your Own Key).

**Versão:** 0.2.0 — **Python:** >=3.13 — **Stack:** Django 5.x + PostgreSQL + Redis/Celery + Neo4j + ChromaDB + LangGraph

---

## Sumario

- [Visao Geral](#visao-geral)
- [Arquitetura](#arquitetura)
- [Como Criar Agentes](#como-criar-agentes)
- [Orquestracao e Execucao](#orquestracao-e-execucao)
- [Personalizacao de Agentes](#personalizacao-de-agentes)
- [Ativacao e Governanca](#ativacao-e-governanca)
- [Agent-to-Agent (A2A)](#agent-to-agent-a2a)
- [Motor de RAG GraphHibrido](#motor-de-rag-graphhibrido)
- [Setup e Configuracao](#setup-e-configuracao)
- [Comandos Uteis](#comandos-uteis)

---

## Visao Geral

O **Harness Base PME** e uma plataforma para empresas (PMEs) criarem **agentes de IA no-code** dentro de um ambiente **multi-tenant**, **seguro**, **auditavel** e com **cobranca recorrente**. O foco e o funcionario comum: ele nao precisa saber de engenharia de prompt nem de infraestrutura — descreve o agente num designer visual, define gates de aprovacao e o agente executa tarefas deterministicas sob governanca.

### Apps (12)

| App | Responsabilidade |
|-----|------------------|
| `multi_tenant` | Tenants, departamentos, funcionarios, niveis de governanca |
| `billing_byok` | Planos, faturas, BYOK, 13 provedores LLM, roteador, Vault |
| `agente_runtime` | Templates de agente, sessoes de execucao, grafo ReAct |
| `skills` | Catalogo reutilizavel de skills, compilacao, wizard creator |
| `ferramentas` | MCP (39 presets), ToolBus, REST tools, logs de chamada |
| `contexto` | Pipeline de contexto em 5 camadas + compactacao |
| `rag` | Motor GraphHibrido (ChromaDB + Neo4j + Geracao) |
| `memoria` | Memoria episodica e RAG lexical escopado |
| `permissoes` | Sandbox, eventos de seguranca, RBAC |
| `verificacao` | Verificacao de artefatos (pass/fail + correcao) |
| `a2a_hub` | Protocolo Agent-to-Agent, delegacao entre agentes |
| `interface_no_code` | Designer no-code, chat, inbox de aprovacoes, billing hub |

---

## Arquitetura

### Diagrama de Camadas

```
┌─────────────────────────────────────────────────────────────────────┐
│                       INTERFACE NO-CODE                             │
│     Designer Visual · Chat do Agente · Inbox Aprovacoes · Billing   │
└────────────────────────────────┬────────────────────────────────────┘
                                 │ HTTP
┌────────────────────────────────▼────────────────────────────────────┐
│                        AGENTE RUNTIME                               │
│     AgentTemplate → AgentSession → LangGraph StateGraph             │
│     ReAct Loop: agente → gate → ferramenta → agente (loop)         │
└──────┬──────────┬───────────┬───────────┬──────────┬───────────────┘
       │          │           │           │          │
┌──────▼───┐ ┌───▼─────┐ ┌──▼──────┐ ┌──▼─────┐ ┌─▼──────────┐
│contexto  │ │ skills  │ │ferram.  │ │verif.  │ │ permissoes │
│5 camadas │ │compilad.│ │MCP+REST │ │artefato│ │ sandbox    │
└──────┬───┘ └───┬─────┘ └──┬──────┘ └──┬─────┘ └────────────┘
       │         │           │           │
┌──────▼─────────▼───────────▼───────────▼───────────────────────┐
│                    CONHECIMENTO & LLM                            │
│  ┌──────────────┐  ┌──────────────┐  ┌───────────────────────┐ │
│  │     rag      │  │  billing_byok│  │       a2a_hub         │ │
│  │ ChromaDB +   │◄►│ RoteadorLLM  │  │ Agent-to-Agent bridge │ │
│  │ Neo4j + Gen  │  │ 13 providers │  │ JSON-RPC delegation   │ │
│  └──────────────┘  │ Vault + BYOK │  └───────────────────────┘ │
│                    └──────────────┘                              │
└──────────────────────────────────────────────────────────────────┘
```

### Princips Arquiteturais

- **Django inegociavel** — gerenciado por `uv` (pyproject.toml)
- **Multi-tenant rigido** — `TenantScopedManager` + filtros em toda consulta (incluindo ChromaDB e Neo4j)
- **"Codigo impoe, prompt sugere"** — escopo imposto em codigo, nunca confiado ao prompt
- **Chaves nunca em claro** — roteador + Vault (Fernet em dev; HashiCorp em prod)
- **Baixo acoplamento** — apps integram-se por contrato de servico

### Infraestrutura

| Recurso | Uso |
|---------|-----|
| PostgreSQL | Banco relacional principal |
| Redis | Broker/fila do Celery |
| Neo4j 5.x | Grafo de conhecimento do RAG |
| ChromaDB | Base vetorial local (fastembed ONNX, sem GPU) |

---

## Como Criar Agentes

### Wizard de 4 Etapas

Acesse o wizard em `http://127.0.0.1:8000/agentes/novo/` ou clique em "Novo Agente" no painel.

#### Etapa 1 — Identidade

| Campo | Descricao |
|-------|-----------|
| `nome` | Nome do agente (ex: "Assistente Comercial") |
| `cargo` | Funcao/cargo (ex: "Consultor de Vendas") |
| `persona_prompt` | Instrucao principal que define o comportamento |
| `departamento` | Departamento ao qual pertence |
| `responsavel` | Funcionario criador (owner) |

#### Etapa 2 — Hiperparametros

| Parametro | Faixa | Efeito |
|-----------|-------|--------|
| `temperature` | 0.0 - 2.0 | Controle de criatividade (0 = deterministico, 2 = criativo) |
| `top_p` | 0.0 - 1.0 | Amostragem por nucleo de probabilidade |
| `max_tokens` | 1 - 128000 | Limite de tokens na resposta |
| `frequency_penalty` | 0.0 - 2.0 | Penalidade por repeticao |
| `presence_penalty` | 0.0 - 2.0 | Penalidade por novelha |

#### Etapa 3 — Ferramentas

- **MCP Servers**: selecione servidores MCP pre-configurados (39 presets disponiveis) ou crie novos
- **Skills**: vincule skills do catalogo (enterprise ou departamental)
- **REST Tools**: integre APIs REST externas via configuracao visual

#### Etapa 4 — Blueprint

Escolha o modo de execucao:

| Blueprint | Descricao |
|-----------|-----------|
| `react_loop` | **(Padrao)** Loop ReAct com LLM + ferramentas + gates de aprovacao |
| `chat` | Modo conversacional, disparado por mensagens do funcionario |
| `executor` | Automacao periodica, sem loop humano |

### Ciclo de Vida do Agente

```
RASCUNHO → PRONTO → ATIVO ⇄ PAUSADO → DESATIVADO
    │         │        │
    │    compilacao   sessoes executando
    │    de skills     com aprovacoes
    └────────────────────────────────────────┘
              diagnostico de prontidao
```

**Transicoes:**
- `RASCUNHO` → `ATIVO`: apos compilacao de skills e verificacao de prontidao
- `ATIVO` → `PAUSADO`: pausa todas as sessoes ativas
- `PAUSADO` → `ATIVO`: retoma operacao
- Qualquer → `DESATIVADO`: desativa permanente

**Diagnostico de prontidao** (`diagnostico_prontidao()`):
Verifica se o agente tem: persona definida, spec compilada, modelo LLM configurado e skills atualizadas.

---

## Orquestracao e Execucao

### O Loop ReAct

O coracao da plataforma e o **loop ReAct** (Reason + Act) implementado com LangGraph:

```
                    ┌──────────────────┐
                    │     INICIO       │
                    └────────┬─────────┘
                             ▼
                    ┌──────────────────┐
                    │      agente      │ ◄── LLM decide proxima acao
                    │  (chama modelo)  │
                    └────────┬─────────┘
                             ▼
                    ┌──────────────────┐
                    │       gate       │ ◄── Verifica aprovacao
                    │  (approval?)     │     necessaria
                    └────────┬─────────┘
                        ┌────┴────┐
                        │         │
                   aprovado   precisa aprovacao
                        │         │
                        ▼         ▼
               ┌──────────────┐  ┌──────────────────┐
               │  ferramenta  │  │   interrupt()    │
               │ (ToolBus)    │  │   aguarda humano │
               └──────┬───────┘  └──────────────────┘
                      │
                      ▼
               ┌──────────────┐
               │   observar   │ ◄── Avalia resultado
               └──────┬───────┘
                      │
              ┌───────┴───────┐
              │               │
         fim ou loop     continua
              │               │
              ▼               ▼
        ┌──────────┐   volta ao agente
        │   FIM    │
        └──────────┘
```

### Sessoes de Execucao

Cada interacao com um agente cria uma **sessao**:

```python
from agente_runtime.models import AgentSession

# Criar sessao
sessao = AgentSession.objects.create(
    agent_template=template,
    employee=funcionario,
    max_turns=15
)
```

**Estados da sessao:**
- `CRIANDO` → `EXECUTANDO` → `CONCLUIDA` / `FALHOU` / `AGUARDANDO_APROVACAO`

**Componentes da sessao:**
- **Mensagens**: historico completo LLM (user/assistant/tool)
- **Turno atual**: quantos ciclos LLM+tool ja rodaram
- **Custo acumulado**: tokens e custo em USD
- **Status**: permite pausa e retomada

### Execucao Assincrona (Celery)

```python
from agente_runtime.tasks import executar_sessao

# Dispara execucao async
executar_sessao.delay(sessao.id, "Qual o faturamento do mes?")
```

### Retomada apos Aprovacao

```python
from agente_runtime.tasks import retomar_sessao

# Decisao do humano: {aprovado: True} ou {aprovado: False, motivo: "..."}
retomar_sessao.delay(sessao.id, decisao)
```

### Checkpointer (Persistencia de Estado)

O grafo mantem estado persistente entre chamadas:

- **Producao**: `PostgresSaver` (banco Django)
- **Desenvolvimento**: `SqliteSaver` (arquivo local)
- **Thread ID**: `session_id` (cada sessao e um thread isolado)

---

## Personalizacao de Agentes

### Sistema de Skills

Skills sao capacidades reutilizaveis que definem ferramentas, gates, persona e limites do agente.

#### Hierarquia de Resolucao

```
Skills Enterprise (departamento=null)
    ↓ override por nome
Skills Departamentais
    ↓ override por nome
Skills do Agente (via AgentSkill pivot)
```

#### Estrutura de uma Skill (SKILL.md)

```markdown
---
harness:
  blueprint: react_loop
  tools:
    - analise_sql
    - gerar_relatorio
  gates:
    - nome: aprovacao_humana
      tipo: aprovacao
  max_turns: 15
  budget_limit: 5.0
  output_schema:
    type: object
    properties:
      resumo: {type: string}
---

# Analista de Dados

Voce e um analista de dados especializado em SQL e visualizacao...

## Ferramentas
- analise_sql: execute queries no banco de dados
- gerar_relatorio: crie relatorios em PDF
```

#### Compilacao de Skills

Quando skills sao vinculadas a um agente, elas sao **compiladas** em `spec_json`:

1. **Tools**: uniao de todas as skills (vazio = todas disponiveis)
2. **Gates**: deduplicados por nome, primary skill vence
3. **Persona**: da primary skill ou do `persona_prompt` do template
4. **Blueprint**: da primary skill ou `react_loop` (padrao)
5. **Limites**: max entre todas as skills

#### Skill Creator (Geracao Automatica)

```python
from skills.creator import gerar_skill_markdown

skill_md = gerar_skill_markdown(
    nome="Assistente Comercial",
    descricao="Ajuda com propostas comerciais e follow-up",
    categoria="comunicacao"  # comunicacao|dados|office|gestao|custom
)
# Retorna SKILL.md completo com frontmatter e instrucoes
```

**Categorias e ferramentas padrao:**

| Categoria | Ferramentas | Max Turns | Budget |
|-----------|------------|-----------|--------|
| `comunicacao` | comm_skill, email_skill | 10 | $3.00 |
| `dados` | analise_sql, gerar_visualizacao | 15 | $5.00 |
| `office` | file_skill_office, file_skill_excel | 10 | $3.00 |
| `gestao` | supervisao_departamento, approval_skill | 10 | $4.00 |
| `custom` | file_skill_office | 10 | $3.00 |

### Ferramentas MCP (Model Context Protocol)

MCP permite conectar o agente a servidores externos de ferramentas.

#### 39 Presets Disponiveis

| Categoria | Exemplos |
|-----------|----------|
| Email | Gmail, Outlook, SendGrid |
| Docs | Google Docs, Notion, Confluence |
| Messaging | Slack, Discord, Teams |
| CRM | Salesforce, HubSpot |
| Financeiro | Stripe, PayPal |
| Busca | Google Search, Bing |
| Codigo | GitHub, GitLab |
| Dados | PostgreSQL, MySQL, DuckDB |
| Infra | Docker, Kubernetes |
| Monitor | Sentry, Datadog |

#### Instalacao de Preset

```
Dashboard → MCP Hub → Presets → [Instalar] → Configurar API Key → Ativar
```

#### Configuracao Manual (STDIO)

```python
from ferramentas.models import McpServerConnector

McpServerConnector.objects.create(
    tenant=tenant,
    name="Meu Servidor MCP",
    transport_type="STDIO",
    command="python",
    args='["-m", "meu_mcp_server"]',
    is_active=True
)
```

#### Configuracao Manual (SSE)

```python
McpServerConnector.objects.create(
    tenant=tenant,
    name="API Externa",
    transport_type="SSE",
    endpoint_url="https://api.exemplo.com/mcp",
    is_active=True
)
```

### Ferramentas REST (No-Code)

Integre qualquer API REST sem codigo:

```python
from ferramentas.models import RestToolConfig

RestToolConfig.objects.create(
    tenant=tenant,
    name="Consultar CEP",
    method="GET",
    url="https://viacep.com.br/ws/{cep}/json/",
    auth_type="none",
    requer_aprovacao=False
)
```

**Suporta:** GET, POST, PUT, PATCH, DELETE | Auth: none, api_key, bearer, oauth2 | Response mapping via JSONPath.

### Provedores LLM (BYOK)

13 provedores suportados via Bring Your Own Key:

| Provedor | Tipo |
|----------|------|
| OpenAI | API Key |
| Anthropic | API Key |
| DeepSeek | API Key |
| Azure OpenAI | Endpoint + Key |
| Ollama | Local |
| Groq | API Key |
| NVIDIA | API Key |
| Grok (xAI) | API Key |
| OpenRouter | API Key |
| Together AI | API Key |
| Fireworks AI | API Key |
| Perplexity | API Key |
| DeepInfra | API Key |

#### Configuracao por Agente

```
Dashboard → Agentes → [Editar] → Modelo LLM → Selecionar provedor e modelo
```

O sistema resolve a chave via Vault em tempo de execucao — a chave nunca e exposta ao agente.

---

## Ativacao e Governanca

### Gates de Aprovacao

Cada ferramenta pode exigir aprovacao humana antes de executar:

```json
{
  "gates_config": [
    {
      "nome": "aprovacao_humana",
      "tipo": "aprovacao"
    },
    {
      "nome": "aprovacao_financeira",
      "tipo": "aprovacao",
      "limite_usd": 100
    }
  ]
}
```

#### Fluxo de Aprovacao

```
Agente tenta usar ferramenta com gate
    │
    ▼
interrupt() — grafo congela, estado salvo
    │
    ▼
InboxDeAprovacao — humano visualiza proposta
    │
    ├── APROVAR → grafo retoma, ferramenta executa
    ├── EDITAR   → grafo retoma com payload modificado
    └── REJEITAR → ferramenta removida, sessao encerra
```

#### Interface de Aprovacao

```
Dashboard → Inbox → [Acao Pendente]
    ├── Ver descricao da acao proposta
    ├── Ver payload proposto pelo agente
    ├── Aprovar / Editar / Rejeitar
    └── Adicionar feedback
```

### Seguranca e Auditoria

- **SecurityEvent**: eventos imutaveis (path traversal, comando negado, egress bloqueado)
- **ToolCallLog**: cada chamada de ferramenta auditada com args, resultado e duracao
- **AgentTraceEvent**: trilha completa do grafo (no, tipo, custo, duracao)
- **CustoRecurso**: rastreamento de custo por recurso (LLM, tool, MCP, API)
- **A2aDelegationLog**: auditoria de delegacoes entre agentes

### Niveis de Governanca

```
Super Admin → Admin do Tenant → Supervisor → Gestor → Funcionario
     │              │              │          │          │
  tudo        gerenciar       criar       gerenciar  usar
              tenant         agentes     depart.    agentes
```

---

## Agent-to-Agent (A2A)

O protocolo A2A permite que agentes de diferentes tenants ou organizacoes se comuniquem.

### Conceitos

| Elemento | Descricao |
|----------|-----------|
| **A2aAgentCard** | Cartao de identificacao do agente remoto (endpoint, skills, auth) |
| **A2aConnector** | Conexao ativa entre tenant e agente remoto |
| **A2aDelegationLog** | Auditoria de todas as operacoes delegadas |

### Registrar Agente Externo

```
Dashboard → A2A Hub → Novo Agente → Preencher card_url → Importar
```

O sistema busca o `.well-known/agent.json` no endpoint remoto e importa automaticamente.

### Delegar Tarefa

```python
from a2a_hub.services.bridge import delegar_tarefa

resultado = delegar_tarefa(
    connector=conexao,
    mensagem="Analise os dados de vendas do Q1",
    configuration={"preferred_tools": ["analise_sql"]}
)
# resultado = {task_id, status, duracao_ms}
```

### Fluxo Completo

```
Agente Local → skill com ferramenta A2A
    │
    ▼
delegar_tarefa() → JSON-RPC para endpoint remoto
    │
    ▼
Agente Remoto processa → retorna resultado
    │
    ▼
A2aDelegationLog audita → resultado volta ao agente local
```

---

## Motor de RAG GraphHibrido

Pipeline completo: Ingestao → Embeddings → Grafo → Recuperacao → Geracao.

### Pipeline

```
Documento (PDF, DOCX, TXT, MD, HTML)
    │
    ▼
Extracao → Conversao para Markdown
    │
    ▼
Chunking → Divisao em trechos
    │
    ▼
Embeddings (fastembed ONNX, CPU) → ChromaDB (base vetorial)
    │
    ▼
Extracao de Entidades/Relacoes (LLM + schema estrito)
    │
    ▼
Neo4j (grafo ontologico) → MERGE idempotente
    │
    ▼
Recuperacao Hibrida → Vetor + Grafo + Geracao
```

### Uso

```python
from rag.servico import recuperar_contexto, debug_pipeline

# Recuperar contexto hibrido
resultado = recuperar_contexto(department, "Qual a politica de ferias?")
print(resultado["contexto"])

# Debug completo por etapa
debug = debug_pipeline(department, "Qual a politica de ferias?")
for etapa, dados in debug.items():
    print(f"{etapa}: {len(dados)} resultados")
```

### Indexar Documentos

```python
from rag.pipeline import indexar_documento

indexar_documento(department_id, "caminho/do/arquivo.pdf")
```

---

## Setup e Configuracao

### Pre-requisitos

- Python **3.13+**
- [uv](https://docs.astral.sh/uv/) (gerenciador de pacotes)
- Docker (para PostgreSQL/Redis/Neo4j)
- Git

### Instalacao

```powershell
git clone https://github.com/nex2u-iagen/harness-pme.git
cd harness-pme
uv sync
```

### Variaveis de Ambiente

Copie e ajuste:

```powershell
Copy-Item .env.example .env
```

| Variavel | Exemplo | Observacao |
|----------|---------|-----------|
| `DJANGO_SECRET_KEY` | chave forte | troque em producao |
| `DJANGO_DEBUG` | `True` | `False` em producao |
| `DATABASE_URL` | `postgresql://harness:harness@localhost:5432/harness_base_pme` | |
| `REDIS_URL` | `redis://localhost:6379/0` | broker do Celery |
| `VAULT_MODE` | `mock` | `hashicorp` em producao |
| `NEO4J_URI` | `neo4j://localhost:7687` | app `rag` |
| `CHROMA_DB_PATH` | `data/chroma_db` | app `rag` |

### Subir Infraestrutura

```powershell
docker compose up -d              # tudo
docker compose up -d neo4j        # apenas o grafo
```

### Migrar e Iniciar

```powershell
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

- Admin: `http://127.0.0.1:8000/admin/`
- Designer: `http://127.0.0.1:8000/`
- Credenciais: `demo` / `admin123`

### Testes

```powershell
uv run python -m pytest
```

### Celery (Opcional)

```powershell
uv run python -m celery -A harness_base_pme worker -l info
```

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

# Seed de dados demo
uv run python manage.py seed_demo

# Seed de MCP presets
uv run python manage.py seed_mcp_presets

# Seed de skills do sistema
uv run python manage.py seed_system_skills
```

---

## Estrutura de Pastas

```
harness_base_pme/
├── .reversa/                  # config e estado do Reversa
├── _reversa_sdd/              # extração/specs (prd, sdd/, addenda/)
├── _reversa_forward/          # ciclos forward por feature
├── a2a_hub/                   # Agent-to-Agent protocol
├── agente_runtime/            # templates, sessões, grafo ReAct
│   ├── grafo/                 #   runtime, react_loop, checkpointer
│   ├── especificacao/         #   spec parsing
│   ├── seguranca/             #   anti_runaway, observador_custo
│   └── auditoria/             #   registro de eventos
├── billing_byok/              # planos, faturas, BYOK, roteador LLM
│   └── services/              #   gatekeeper, roteador, vault
├── contexto/                  # pipeline de contexto e compactação
├── ferramentas/               # MCP, ToolBus, REST tools
├── interface_no_code/         # designer no-code, chat, inbox
├── memoria/                   # memória episódica e RAG lexical
├── multi_tenant/              # tenants, departamentos, funcionários
├── permissoes/                # sandbox, RBAC, auditoria
├── rag/                       # motor GraphHíbrido (ChromaDB + Neo4j)
├── skills/                    # skills reutilizáveis, creator, analyzer
├── verificacao/               # verificação de artefatos
├── harness_base_pme/          # núcleo Django (settings, urls, celery)
├── docker-compose.yml
├── pyproject.toml
└── .env.example
```

---

## Metodologia Reversa

O projeto segue a metodologia **Reversa**: engenharia reversa e especificacao dirigida.

- **Especificacoes:** `_reversa_sdd/` (prd.md, specs em `sdd/`, addenda)
- **Ciclo forward:** `_reversa_forward/<NNN>-<feature>/` (requirements, roadmap, actions, progress)
- **Skills de entrada:** `reversa`, `reversa-forward`, `reversa-new`, `reversa-docs`, `reversa-migrate`
- **Regra:** o Reversa nunca apaga/modifica arquivos pre-existentes; escreve apenas em `.reversa/`, `_reversa_sdd/`, `_reversa_forward/`

---

## Estado do Projeto

- **12 apps Django** com migracoes aplicadas
- **150+ testes verdes**
- **13 provedores LLM**, **39 presets MCP**, **Tools REST** integradas
- **Wizard de criacao** (4 etapas), edicao completa com hiperparametros
- **A2A Hub** funcional com bridge e auditoria
- **RAG GraphHibrido** (ChromaDB + Neo4j + Geracao)
- Feature forward ativa: `003-motor-de-agentes` — Fase 7 concluida
