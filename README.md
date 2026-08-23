# Harness Base PME

> Plataforma Agent Harness Multi-Tenant — PMEs criam agentes de IA no-code seguros, determinísticos, com faturamento recorrente e BYOK (Bring Your Own Key).

**Versão:** 0.1.0 — **Python:** >=3.13 — **Stack:** Django 5.x + PostgreSQL + Redis/Celery + Neo4j + ChromaDB + uv

---

## Resumo

O **Harness Base PME** é uma plataforma para empresas (PMEs) criarem **agentes de IA no-code** dentro de um ambiente **multi-tenant**, **seguro**, **auditável** e com **cobrança recorrente**. O foco é o funcionário comum: ele não precisa saber de engenharia de prompt nem de infraestrutura — descreve o agente num designer visual, define gates de aprovação e o agente executa tarefas determinísticas sob governança.

O sistema é construído sobre **Django** (inegociável), organizado em **11 apps** de alta coesão e baixo acoplamento. Cada tenant (empresa) é isolado por departamento, com LGPD e auditoria desde a fundação. O projeto também embute um **motor de RAG GraphHíbrido** (Vetor + Grafo + Geração) portado do livro *HybridRAG*, independente da memória episódica existente.

O desenvolvimento segue a metodologia **Reversa**: engenharia reversa e especificação dirigida, com ciclo forward (requirements → plan → to-do → coding → sync) registrado em `_reversa_sdd/` e `_reversa_forward/`.

---

## Objetivos

1. **Empoderar PMEs** a criar agentes de IA próprios sem escrever código, sobre dados da própria empresa.
2. **Garantir segurança e governança**: sandbox de execução, allowlist de comandos/egress, aprovação humana de ações mutáveis e trilha de auditoria completa.
3. **Multi-tenant com isolamento rígido**: nenhum dado cruza entre empresas ou departamentos (LGPD).
4. **Faturamento recorrente + BYOK**: planos com limites, controle de tokens/custo por sessão e uso de chave própria do cliente via Vault.
5. **Recuperação de conhecimento de alta precisão**: motor GraphHíbrido (vetor + grafo + geração) com observabilidade de debug por etapa.
6. **Determinismo e reprodutibilidade**: agente age sob templates, gates e checklists, com verificação de artefatos e correção em ciclos.

---

## Apps (11)

| App | Responsabilidade | Modelos principais |
|-----|------------------|--------------------|
| `multi_tenant` | Fundação de multi-tenancy: empresas, departamentos, funcionários, governança | `Tenant`, `Department`, `Employee`, `GovernanceLevel` |
| `billing_byok` | Planos, faturas, configuração BYOK, roteamento de LLM, Vault e gatekeeper | `BillingPlan`, `Invoice`, `TenantByokConfig` + `RoteadorLLM`, `Vault` |
| `agente_runtime` | Templates de agente e sessões de execução com estado e trilha de custo | `AgentTemplate`, `AgentSession`, `SessionStep` |
| `contexto` | Pipeline de contexto em 5 camadas por volatilidade + compactação | `ContextProfile`, `CompactionEvent`, `PipelineDeContexto` |
| `ferramentas` | Integração com ferramentas e servidores MCP externos | `McpServerConnector`, `ToolCallLog` |
| `permissoes` | Segurança, sandbox e auditoria de eventos | `SecurityEvent`, `SandboxInstance` |
| `memoria` | Memória episódica e RAG lexical escopado por departamento | `EpisodicMemory`, `SemanticDocument`, `SemanticDocumentChunk`, `RagQueryLog` |
| `verificacao` | Verificação de artefatos gerados pelo agente (pass/fail + correção) | `VerificationResult` |
| `interface_no_code` | Designer visual, chat do agente, inbox de aprovações, billing hub | `ApprovalRequest`, `AgentSkill` |
| `rag` | **Motor de RAG GraphHíbrido** (Vetor + Grafo Neo4j + Geração) independente | `RagDocumento`, `RagChunk`, `RagQueryLog` |
| `harness_base_pme` | Núcleo do projeto (settings, urls, celery, wsgi/asgi) | — |

### Detalhamento dos apps

**`multi_tenant`** — Cada `Tenant` é uma empresa com `Department`s e `Employee`s. O `TenantScopedManager` impõe o filtro por tenant/departamento em toda consulta, evitando vazamento entre empresas. `GovernanceLevel` permite níveis customizados de permissão criados pelo super admin.

**`billing_byok`** — `BillingPlan` define limites (departamentos, agentes, tokens mensais, BYOK). `Invoice` registra faturamento por período. `TenantByokConfig` guarda **apenas referências de Vault** — a chave nunca é persistida em claro. `RoteadorLLM` decide o provedor (plataforma ou BYOK: openai/anthropic/deepseek/azure/ollama) e injeta a chave na camada de transporte HTTP. `Vault` tem adaptador mock (Fernet local) para dev e HashiCorp para produção.

**`agente_runtime`** — `AgentTemplate` é o agente desenhado no no-code (persona + SKILL.md). `AgentSession` persiste o estado do grafo de execução, turno atual, limite e custo acumulado. `SessionStep` é a trilha de auditoria passo a passo.

**`contexto`** — `PipelineDeContexto` monta o contexto do agente em 5 camadas ordenadas por volatilidade (perfil do tenant → memória de longo prazo → instruções → histórico curto → turno atual), formatando para o provedor ativo (XML/JSON). `CompactionEvent` registra truncamentos/podas/sumarizações.

**`ferramentas`** — `McpServerConnector` conecta a servidores MCP externos via STDIO ou SSE. `ToolCallLog` audita cada chamada de ferramenta.

**`permissoes`** — `SecurityEvent` registra eventos imutáveis de segurança (path traversal, comando negado, egress bloqueado, sandbox destruída, decisão de aprovação). `SandboxInstance` controla o ciclo de vida da sandbox da sessão.

**`memoria`** — `EpisodicMemory` guarda memória de curto prazo do funcionário. `SemanticDocument`/`SemanticDocumentChunk` indexam conhecimento. `AgenteRag` (em `memoria/rag.py`) faz busca lexical escopada por departamento; o motor semântico/grafo fica no app `rag`.

**`verificacao`** — `VerificationResult` registra o resultado da verificação de artefatos (pass/fail) com detalhes e contagem de ciclos de correção.

**`interface_no_code`** — Views/templates da interface: designer de agentes, chat com o agente, inbox de aprovações (aprovar/editar/rejeitar), relatório de sessão e billing hub.

**`rag`** — Motor GraphHíbrido independente (não importa `memoria`): ingestão multi-formato → markdown → chunks → embeddings ONNX em CPU (fastembed) → base vetorial ChromaDB → schema ontológico + extração de entidades/relações via LLM com schema estrito → agregação map-reduce sem LLM → grafo **Neo4j** real com MERGE idempotente → recuperação híbrida (vetor + grafo) → geração via `RoteadorLLM`. Expõe `recuperar_contexto` e `debug_pipeline` por etapa.

---

## Arquitetura

### Visão geral

```
                     ┌─────────────────────────────────────────────┐
                     │              interface_no_code              │
                     │  designer · chat · inbox · billing hub       │
                     └──────────────────────┬──────────────────────┘
                                            │ HTTP
              ┌─────────────────────────────▼─────────────────────────────┐
              │                    agente_runtime                          │
              │        AgentTemplate → AgentSession → SessionStep           │
              └───────┬──────────┬───────────┬───────────┬──────────┬──────┘
                      │          │           │           │          │
              ┌───────▼───┐ ┌────▼─────┐ ┌───▼─────┐ ┌───▼────┐ ┌───▼──────┐
              │ contexto   │ │ memoria  │ │ ferram. │ │verif.  │ │ permiso. │
              │ pipeline   │ │ RAG lex. │ │ MCP     │ │artefato│ │ sandbox  │
              └───────────┘ └──────────┘ └─────────┘ └────────┘ └──────────┘
                     │
              ┌──────▼───────────────┐        ┌────────────────────────────┐
              │         rag          │        │         billing_byok       │
              │  ChromaDB + Neo4j +  │◄──────►│  RoteadorLLM + Vault +     │
              │  Geração (GraphHybrid)│  LLM   │  Gatekeeper + planos/faturas│
              └──────────────────────┘        └────────────────────────────┘
```

### Camadas

1. **Apresentação** — `interface_no_code`: HTML/Django templates + views (designer no-code, chat, inbox, relatórios, billing hub).
2. **Orquestração** — `agente_runtime`: cria/executa sessões com estado, limites e auditoria; `contexto` monta o contexto por volatilidade.
3. **Conhecimento** — `memoria` (RAG lexical) e `rag` (GraphHíbrido: ChromaDB + Neo4j), ambos escopados por departamento.
4. **Execução segura** — `ferramentas` (MCP), `permissoes` (sandbox/egress/eventos), `verificacao` (qualidade dos artefatos).
5. **Negócio & governança** — `billing_byok` (planos, fatura, BYOK, roteamento LLM, Vault) e `multi_tenant` (isolamento).

### Princípios

- **Django inegociável**, gerenciado por `uv` (pyproject.toml, uv.lock).
- **Multi-tenant rígido**: `TenantScopedManager` + filtros por `department` em toda consulta, inclusive no ChromaDB (metadados `tenant_id`/`department_id`) e no Neo4j (propriedades `tenantId`/`departmentId` nos nós e relações).
- **"Código impõe, prompt sugere"**: o escopo é imposto em código, nunca confiado ao prompt.
- **Chaves nunca em claro**: roteador + Vault (mock Fernet em dev; HashiCorp em prod).
- **Código, nomes e docstrings em pt-br**.
- **Baixo acoplamento**: o app `rag` não importa `memoria`; integra-se por contrato de serviço (`recuperar_contexto`).

### Infraestrutura externa

| Recurso | Uso | Como subir |
|---------|-----|-----------|
| **PostgreSQL** | Banco relacional principal | `docker compose` (ou DATABASE_URL) |
| **Redis** | Broker/fila do Celery | `docker compose` |
| **Neo4j Enterprise 5.26.9** | Grafo de conhecimento do app `rag` (APOC + GDS) | `docker compose up -d neo4j` |
| **ChromaDB** | Base vetorial local (path `data/chroma_db`) | criada automaticamente |
| **fastembed (ONNX)** | Embeddings multilíngues em CPU (sem GPU) | modelo baixado na primeira execução |

---

## Como iniciar

### Pré-requisitos

- Python **3.13+**
- [uv](https://docs.astral.sh/uv/) (gerenciador de pacotes)
- Docker (para PostgreSQL/Redis/Neo4j)
- Git

### 1. Clonar e instalar

```powershell
git clone <repo-url> harness_base_PME
cd harness_base_PME
uv sync
```

### 2. Configurar ambiente

Copie o exemplo e ajuste:

```powershell
Copy-Item .env.example .env
```

Variáveis principais:

| Variável | Exemplo | Observação |
|----------|---------|-----------|
| `DJANGO_SECRET_KEY` | chave forte | troque em produção |
| `DJANGO_DEBUG` | `True` | `False` em produção |
| `DATABASE_URL` | `postgresql://harness:harness@localhost:5432/harness_base_pme` | |
| `REDIS_URL` | `redis://localhost:6379/0` | broker do Celery |
| `VAULT_MODE` | `mock` | `hashicorp` em produção |
| `NEO4J_URI` / `NEO4J_USERNAME` / `NEO4J_PASSWORD` | `neo4j://localhost:7687` / `neo4j` / senha | app `rag` |
| `CHROMA_DB_PATH` | `data/chroma_db` | app `rag` |

### 3. Subir a infraestrutura

```powershell
docker compose up -d
```

Ou apenas os serviços que for usar:

```powershell
docker compose up -d neo4j        # apenas o grafo do app rag
```

### 4. Migrar e criar super usuário

```powershell
uv run python manage.py migrate
uv run python manage.py createsuperuser
```

### 5. Rodar o servidor

```powershell
uv run python manage.py runserver
```

Acesse:
- Admin: <http://127.0.0.1:8000/admin/>
- Designer no-code: <http://127.0.0.1:8000/>

### 6. Rodar os testes

```powershell
uv run python -m pytest
```

### 7. Worker do Celery (opcional, filas assíncronas)

```powershell
uv run python -m celery -A harness_base_pme worker -l info
```

---

## Usando o motor de RAG (`rag`)

### Subir o grafo Neo4j

```powershell
docker compose up -d neo4j
```

### Indexar um documento (shell)

```powershell
uv run python manage.py shell -c "from rag.pipeline import indexar_documento; indexar_documento(<department_id>, 'caminho/do/arquivo.pdf')"
```

### Debug do pipeline por etapa

```powershell
uv run python manage.py shell -c "from rag.servico import debug_pipeline; print(debug_pipeline(<department>, 'pergunta de teste'))"
```

### Recuperar contexto híbrido

```python
from rag.servico import recuperar_contexto
resultado = recuperar_contexto(department, "Qual a política de férias?")
print(resultado["contexto"])
```

> ⚠️ **Espaço em disco:** o download do modelo de embeddings (`intfloat/multilingual-e5-small`, ~470MB) e o Neo4j exigem espaço e recursos fora do repositório. Em ambientes com disco limitado, libere >1GB antes de rodar a indexação real.

---

## Metodologia Reversa

- **Especificações / extração:** `_reversa_sdd/` (prd.md, specs em `sdd/`, addenda, brainstorms).
- **Ciclo forward (features):** `_reversa_forward/<NNN>-<feature>/` (requirements.md, roadmap.md, actions.md, progress.jsonl, legacy-impact.md, regression-watch.md).
- **Skill de entrada:** digite `reversa` (engenharia reversa), `reversa-forward` (evolução), `reversa-new` (projeto novo), `reversa-docs` (mini-site), `reversa-migrate` (migração), `reversa-agents-help` (catálogo de agentes).
- **Regra não-negociável:** o Reversa **nunca apaga/modifica** arquivos pré-existentes do projeto; escreve apenas em `.reversa/`, `_reversa_sdd/`, `_reversa_forward/`.

---

## Estrutura de pastas

```
harness_base_PME/
├── .reversa/                  # config e estado do Reversa
├── _reversa_sdd/              # extração/specs (prd, sdd/, addenda/)
├── _reversa_forward/          # ciclos forward por feature
├── harness_base_pme/          # núcleo Django (settings, urls, celery)
├── multi_tenant/              # tenants, departamentos, funcionários
├── billing_byok/              # planos, faturas, BYOK, roteador, vault
├── agente_runtime/            # templates e sessões de agente
├── contexto/                  # pipeline de contexto e compactação
├── ferramentas/               # MCP e logs de ferramentas
├── permissoes/                # sandbox, eventos de segurança
├── memoria/                   # memória episódica e RAG lexical
├── verificacao/               # verificação de artefatos
├── interface_no_code/         # designer no-code, chat, inbox, billing hub
├── rag/                       # motor GraphHíbrido (ChromaDB + Neo4j)
├── docker-compose.yml         # PostgreSQL/Redis/Neo4j locais
├── pyproject.toml             # dependências (uv)
└── .env.example               # modelo de configuração
```

---

## Estado do projeto

- 11 apps Django com migracoes aplicadas; `manage.py check` limpo.
- **150 testes verdes** (skills, billing, interface, ferramentas, agente_runtime).
- Feature forward ativa: `003-motor-de-agentes` — **Fase 7 concluida** (T046-T096).
- Wizard de criacao de agente (4 etapas), edicao completa com hiperparametros, MCP e skills.
- 13 provedores LLM, 39 presets MCP (26 STDIO + 13 SSE remotos), Tools REST integradas ao runtime.
- Busca e paginacao na pagina de MCPs, navegacao intuitiva com populares para escritorios.
- Sidebar "Agentes" (ex-Designer), configuracoes consolidadas com modelo padrao do harness.#   h a r n e s s - p m e  
 #   h a r n e s s - p m e  
 