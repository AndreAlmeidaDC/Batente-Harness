# Harness Base PME

> Plataforma multi-tenant de agentes de IA no-code para PMEs brasileiras.

**v0.2.0** | Python 3.13+ | Django 5.x | LangGraph | PostgreSQL + pgvector + Neo4j + DuckDB

---

## Visao Geral

O Harness Base PME é uma plataforma para empresas de pequeno e médio porte criar, operar e governar agentes de IA sem depender de conhecimento técnico profundo em infraestrutura, prompts ou automação.

Ele combina:

- multi-tenancy e organização por empresa/departamento
- orquestração de agentes com workflows e gates
- RAG híbrido com memória e contexto
- ferramentas MCP, REST e integrações
- billing e BYOK para provedores de LLM
- observabilidade, auditoria e compliance
- interface no-code para operação humana

### Como funciona

```text
Supervisor cria agente
      ↓
Define persona, objetivos e ferramentas
      ↓
Funcionário usa o chat ou wizard
      ↓
Agente executa: LLM → Gate → Tool → Verificação → Resposta
      ↓
Sessão, custo e auditoria ficam registrados
```

### Diferenciais principais

- Multi-tenant e isolamento por empresa
- Interface no-code com criação guiada
- Segurança com sandbox, RBAC e governança
- Rastreamento de uso, custo e decisão
- Integração com MCP, plugins e agentes A2A
- Observabilidade (OpenTelemetry → Phoenix) e rotina de conformidade LGPD/PL 2338 **assistida por ferramenta, não certificada**

### Status de conformidade (o que é e o que não é)

Esta seção existe para que ninguém leia capacidades como garantias. O que o
produto **faz** é verificável no código e nos testes; o que ele **não** faz é
certificação externa.

| Capacidade | Estado real | Onde conferir |
|------------|-------------|----------------|
| Isolamento por tenant | Implementado, com testes negativos (vazamento probado como falha) | `interface_no_code/tests/test_isolamento.py` |
| Retenção e anonimização LGPD | Implementado, estritamente por tenant, com `--dry-run` | `observabilidade/compliance.py`, `observabilidade/tests/test_retencao_tenant.py` |
| DPIA (Art. 26) | Gerador de relatório com base legal e riscos **declarados pelo controlador** | `observabilidade/compliance.py::gerar_dpia` |
| Trilha de auditoria (PL 2338) | Registros de execução/aprovação com prazo de retenção próprio | `observabilidade/compliance.py` |
| **Certificação LGPD/PL 2338** | **Não há** — não existe auditoria externa, selo ou laudo | — |
| **Sandbox de execução** | Implementado para provider `docker`; exige daemon no host | `permissoes/sandbox.py` |
| **BYOK com Vault de produção** | Modo `mock` é bloqueado fora de `DEBUG`; adaptador HashiCorp é pendência conhecida (T010) | `billing_byok/services/vault.py` |

O relatório de DPIA é um **modelo** para o controlador adaptar com o DPO da
empresa; o "risco geral BAIXO" que ele imprime é um valor de exemplo, não uma
avaliação jurídica.

### Operação de referência

```bash
# produção: build → migrate → app/celery/beat → health (com versão)
HARNESS_VERSION=0.2.0 docker compose build app
docker compose run --rm migrate
docker compose up -d app celery celery-beat
curl -s http://127.0.0.1:8000/health/     # {"status":"ok","versao":"0.2.0"}

# smoke de release (build + migrate + health + estáticos + chat autenticado)
scripts/smoke_release.sh

# backup/restore, upgrade e rollback: docs/operacao.md
```

- `docs/distribuicao.md` — seção 0: deploy de produção (Docker)
- `docs/operacao.md` — backup, restore, rollback, upgrade e retenção
- `docs/standards/cicd.md` — o que o CI de PR exige (e o que ele não faz)

---

## Sumario

- [Arquitetura do projeto](#arquitetura-do-projeto)
- [Documentacao por modulo](#documentacao-por-modulo)
- [Licenciamento](#licenciamento)
- [Setup rapido](#setup-rapido)
- [Primeiros passos](#primeiros-passos)
- [Stack tecnica](#stack-tecnica)
- [Comandos uteis](#comandos-uteis)

---

## Arquitetura do projeto

```text
┌──────────────────────────────────────────────────────────────┐
│                    INTERFACE NO-CODE                          │
│     Designer · Chat · Aprovação · Billing · Auditoria        │
└──────────────────────────────┬───────────────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│                     AGENTE RUNTIME                           │
│  Templates · Sessões · ReAct Loop · Workflows · Gates       │
└──────┬───────────┬───────────┬──────────┬────────────────────┘
       │           │           │        │
       │           │           │        └──────────────┐
       │           │           │                           │
┌──────▼─────┐ ┌────▼──────┐ ┌────▼─────┐    ┌─────▼──────────┐
│ contexto   │ │ skills    │ │ ferramentas│   │ verificacao    │
│ 5 camadas  │ │ catalogo │ │ MCP/REST   │   │ artefatos      │
└──────┬─────┘ └────┬──────┘ └────┬─────┘    └─────┬──────────┘
       │           │           │                     │
       └───────────┴───────────┴─────────────────────┘
                               │
┌──────────────────────────────▼───────────────────────────────┐
│                  CONHECIMENTO E INTEGRAÇÕES                  │
│ rag · memoria · billing_byok · mcp_hub · a2a_hub            │
└──────────────────────────────────────────────────────────────┘
```

---

## Documentacao por modulo

### 1. Interface, UX e operação

- [interface_no_code/README.md](interface_no_code/README.md) — designer, chat, inbox e experiência no-code
- [auditoria/README.md](auditoria/README.md) — dashboard, timeline, score de conformidade
- [super_admin/README.md](super_admin/README.md) — gestão do ambiente e tenants

### 2. Agentes, runtime e governança

- [agente_runtime/README.md](agente_runtime/README.md) — runtime, sessões e workflows
- [permissoes/README.md](permissoes/README.md) — RBAC, sandbox e segurança
- [verificacao/README.md](verificacao/README.md) — validação e correção de artefatos
- [skills/README.md](skills/README.md) — skills reutilizáveis e catálogo

### 3. RAG, memória e contexto

- [contexto/README.md](contexto/README.md) — pipeline de contexto e compactação
- [memoria/README.md](memoria/README.md) — memória episódica e recuperação
- [rag/README.md](rag/README.md) — arquitetura híbrida com vetores e grafos

### 4. Ferramentas e integrações

- [ferramentas/README.md](ferramentas/README.md) — ToolBus, MCP e integrações REST
- [mcp_hub/README.md](mcp_hub/README.md) — marketplace de presets e gestão de conectores
- [a2a_hub/README.md](a2a_hub/README.md) — delegação e comunicação entre agentes
- [plugin/README.md](plugin/README.md) — plugins e adaptação de ecossistemas externos
- [billing_byok/README.md](billing_byok/README.md) — faturamento, provedores e BYOK

### 5. Operação, audit e compliance

- [observabilidade/README.md](observabilidade/README.md) — métricas, traces e monitoramento
- [multi_tenant/README.md](multi_tenant/README.md) — tenancies e governança corporativa

### 6. Setup e onboarding

- [docs/setup-leigo/README.md](docs/setup-leigo/README.md) — onboarding guiado para instalação
- [docs/setup-leigo/04-sistemas-operacionais.md](docs/setup-leigo/04-sistemas-operacionais.md) — Windows, macOS e Linux

---

## Licenciamento

Este projeto é distribuído sob a GNU General Public License v3.0 (GPLv3).

### O que isso significa

- o código é open source
- a comunidade pode estudar, usar e adaptar o projeto
- derivações devem manter a mesma licença GPL
- o projeto não é distribuído como software proprietário fechado

A intenção aqui é manter o projeto em um modelo colaborativo e transparente, sem trilha comercial de software fechado.

- [LICENSE](LICENSE)
- [docs/licenca.md](docs/licenca.md)

---

## Setup rapido

### Opção 1 — Modo dev (mais simples)

```bash
git clone <url-do-repositorio>
cd <nome-do-repositorio>
bash scripts/setup_leigo.sh 1
```

### Opção 2 — Modo full (stack completa)

```bash
git clone <url-do-repositorio>
cd <nome-do-repositorio>
bash scripts/setup_leigo.sh 2
```

### Iniciar a aplicação

```bash
uv run python manage.py runserver 127.0.0.1:8000
```

Acesse:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/admin/

> Para uma experiência guiada passo a passo, veja [docs/setup-leigo/README.md](docs/setup-leigo/README.md).

---

## Primeiros passos

### 1. Criar um agente

1. Acesse a home da aplicação
2. Use o wizard para criar o agente
3. Defina persona, objetivos, skills e gates
4. Salve e teste a conversa

### 2. Configurar integrações

1. Acesse a área de ferramentas ou MCP
2. Instale presets ou conectores
3. Configure chaves e níveis de acesso
4. Ative para o departamento ou tenant correto

### 3. Monitorar

1. Acesse a auditoria
2. Revise logs, custo e aprovações
3. Valide o cumprimento de regras e compliance

---

## Stack tecnica

| Camada | Tecnologia |
|--------|-----------|
| Runtime | Python 3.13+ / Django 5.x |
| Orquestração | LangGraph |
| Banco relacional | PostgreSQL + pgvector |
| Analítica local | DuckDB |
| Grafo | Neo4j Community |
| Fila | Redis + Celery |
| Vetores | ChromaDB |
| LLM | múltiplos provedores com BYOK |
| Ferramentas | MCP + REST + plugins |
| Observabilidade | OpenTelemetry + Phoenix (traces de LLM sem prompt/resposta) |
| Compliance | Rotinas LGPD/PL 2338 (anonimização, retenção por tenant, DPIA) — **sem certificação externa** |

---

## Comandos uteis

```bash
# instalar dependências
uv sync

# criar variáveis de ambiente
cp .env.example .env

# aplicar migrações
uv run python manage.py migrate

# criar super admin
uv run python manage.py createsuperuser

# iniciar servidor
uv run python manage.py runserver 127.0.0.1:8000

# subir stack completa (Docker)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis neo4j phoenix
```

---

## Status do projeto

Este repositório já conta com documentações e módulos organizados por área. A maioria dos apps possui seu README próprio, e a navegação principal ficou centralizada neste arquivo para apresentação e onboarding.

Se for necessário expandir a documentação, o ponto de entrada ideal continua sendo este README e a pasta [docs/setup-leigo/README.md](docs/setup-leigo/README.md).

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
├── agent_designer/            # agendamento, auditoria, chat-teste
├── auditoria/                 # dashboard de auditoria, timeline, score
├── permissoes/                # sandbox, RBAC, eventos de seguranca
├── verificacao/               # verificacao de artefatos
├── plugin/                    # sistema de plugins
├── observabilidade/           # OTEL, compliance, evals, metrics
├── super_admin/               # gerenciamento de tenants
├── harness_base_pme/          # nucleo Django (settings, urls, celery)
├── docs/                      # documentacao adicional
├── docker-compose.yml         # Postgres, Redis, Neo4j, Phoenix, Celery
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

**Estado atual:** 18 apps | 1.380+ testes | 17 provedores LLM | 42 presets MCP | Feature 008 concluída (correções 2.0: 36/36)
