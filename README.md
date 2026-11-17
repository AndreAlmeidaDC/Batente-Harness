# Harness Base PME

> Plataforma multi-tenant de agentes de IA no-code para PMEs brasileiras — com governança de IA, conformidade LGPD/PL 2338 e ISO/IEC 42001:2023.

**v0.2.0** | Python 3.13+ | Django 5.x | LangGraph | PostgreSQL + EpochDB (RAG) + DuckDB  
**Status:** Fase 008 concluída (correções 2.0: 36/36) | Feature 009 concluída (EpochDB) | Governança implementada

---

## Visao Geral

O Harness Base PME é uma plataforma para empresas de pequeno e médio porte criar, operar e governar agentes de IA sem depender de conhecimento técnico profundo em infraestrutura, prompts ou automação.

Ele combina:

- Multi-tenancy e organização por empresa/departamento com isolamento rígido de dados
- Orquestração de agentes com workflows ReAct, gates e verificacao de artefatos
- RAG híbrido com vetores + grafo sobre EpochDB (banco unico)
- Ferramentas MCP, REST e integracoes (A2A, plugins)
- Billing e BYOK para 17 provedores de LLM com Vault de chaves
- Observabilidade (OpenTelemetry → Phoenix), metricas de custo e latencia
- Interface no-code para operacao humana (designer, chat, inbox de aprovacao)
- Governança de IA: política de IA, SGIA, gestão de risco, direitos do titular (LGPD)

### Como funciona

```text
Supervisor cria agente
      ↓
Define persona, objetivos e ferramentas
      ↓
Funcionario usa o chat ou wizard
      ↓
Agente executa: LLM → Gate → Tool → Verificação → Resposta
      ↓
Sessão, custo e auditoria ficam registrados (trilha imutável)
```

### Diferenciais principais

- Multi-tenant e isolamento por empresa (testes de vazamento probados como falha)
- Interface no-code com criação guiada (wizard 4 etapas)
- Segurança com sandbox, RBAC, governança, HSTS e CSP
- Rastreamento de uso, custo e decisão (trilha de auditoria imutável)
- Integração com MCP, plugins e agentes A2A
- Observabilidade (OpenTelemetry → Phoenix) e rotina de conformidade LGPD/PL 2338
- **Governança de IA completa:** política de IA, escopo SGIA, gestão de risco, direitos do titular

---

## Documentacao de Governança e Compliance

> A documentação de governança está organizada em [`docs/governanca/`](docs/governanca/). Leia antes de colocar o sistema em produção.

| Documento | Descricao | Norma |
|-----------|-----------|-------|
| [`politica-ia.md`](docs/governanca/politica-ia.md) | Política oficial de IA — apresentada na instalação e referenciada pelos agentes | ISO 42001 (5.2) · PL 2338 Art. 5º |
| [`escopo-sgia.md`](docs/governanca/escopo-sgia.md) | Escopo do Sistema de Gestão de IA (SGIA) | ISO 42001 (4.3) |
| [`gestao-risco.md`](docs/governanca/gestao-risco.md) | Gestão de risco da IA — identificação, avaliação, tratamento e monitoramento | ISO 42001 (6.1.2, 8.1) · PL 2338 Art. 8º |
| [`lgpd.md`](docs/governanca/lgpd.md) | Conformidade LGPD — direitos do titular, acesso, correção, eliminação, anonimização | LGPD 13.709/2018 |
| [`pl2338.md`](docs/governanca/pl2338.md) | Conformidade PL 2338/2023 — avaliação de impacto, classificação de risco, direito à explicação | PL 2338/2023 |
| [`iso42001.md`](docs/governanca/iso42001.md) | Implementação ISO/IEC 42001:2023 — controles do Anexo A e cláusulas | ISO/IEC 42001:2023 |
| [`README.md`](docs/governanca/README.md) | Índice e matriz de responsabilidade (RACI) | — |

### Direitos do Titular (LGPD Art. 18)

A plataforma implementa um portal de direitos do titular acessível em `/compresa/`:

- **Confirmação** de tratamento: `/compresa/confirmar/`
- **Acesso/Exportação** de dados: `/compresa/exportar/`
- **Correção** de dados pessoais: `/compresa/corrigir/`
- **Eliminação** de dados: `/compresa/eliminar/`
- **Portabilidade**: via `/compresa/exportar/` (JSON)
- **DPIA** (Relatório de Impacto): `/compresa/dpia/`

---

## Status de conformidade (o que é e o que não é)

Esta seção existe para que ninguém leia capacidades como garantias. O que o
produto **faz** é verificável no código e nos testes; o que ele **não** faz é
certificação externa.

| Capacidade | Estado real | Onde conferir |
|------------|-------------|----------------|
| Isolamento por tenant | Implementado, com testes negativos (vazamento probado como falha) | `interface_no_code/tests/test_isolamento.py` |
| Retenção e anonimização LGPD | Implementado, estritamente por tenant, com `--dry-run` | `observabilidade/compliance.py`, `observabilidade/tests/test_retencao_tenant.py` |
| DPIA (Art. 26 LGPD) | Gerador de relatório com base legal e riscos **declarados pelo controlador** | `observabilidade/compliance.py::gerar_dpia` |
| Trilha de auditoria (PL 2338) | Registros de execução/aprovação com prazo de retenção próprio | `observabilidade/compliance.py` |
| Direitos do titular (Art. 18 LGPD) | Portal em `/compresa/` com confirmação, exportação, correção, eliminação | `interface_no_code/views/compliance.py` |
| **Certificação LGPD/PL 2338** | **Não há** — não existe auditoria externa, selo ou laudo | — |
| **Sandbox de execução** | Implementado para provider `docker`; exige daemon no host | `permissoes/sandbox.py` |
| **BYOK com Vault de produção** | Modo `mock` é bloqueado fora de `DEBUG`; adaptador HashiCorp é pendência conhecida | `billing_byok/services/vault.py` |
| **Segurança HTTP (HSTS + CSP)** | Implementada em produção (`_producao.py`) | `harness_base_pme/settings/_producao.py` |

O relatório de DPIA é um **modelo** para o controlador adaptar com o DPO da
empresa; o "risco geral BAIXO" que ele imprime é um valor de exemplo, não uma
avaliação jurídica.

---

## Operação de referência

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
- [Documentacao de governança](#documentacao-de-governanca-e-compliance)
- [Documentacao por modulo](#documentacao-por-modulo)
- [Licenciamento](#licenciamento)
- [Setup rapido](#setup-rapido)
- [Primeiros passos](#primeiros-passos)
- [Stack tecnica](#stack-tecnica)
- [Comandos uteis](#comandos-uteis)
- [Estrutura de Pastas](#estrutura-de-pastas)
- [Documentacao Adicional](#documentacao-adicional)

---

## Arquitetura do projeto

```text
┌──────────────────────────────────────────────────────────────┐
│                    INTERFACE NO-CODE                          │
│     Designer · Chat · Aprovação · Billing · Auditoria        │
└──────────────────────────┬───────────────────────────────────┘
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
- [docs/politica-ia-canvas-e-enforcement.md](docs/politica-ia-canvas-e-enforcement.md) — canvas de Política de IA e guardrails fail-closed

### 3. RAG, memória e contexto

- [contexto/README.md](contexto/README.md) — pipeline de contexto e compactação
- [memoria/README.md](memoria/README.md) — memória episódica e recuperação (curto prazo)
- [memoria_agentica/README.md](memoria_agentica/README.md) — memória agêntica de longo prazo (4 camadas CoALA, EpochDB, dreaming)
- [rag/README.md](rag/README.md) — arquitetura híbrida com vetores e grafos

### 4. Ferramentas, Memória e Integrações

- [ferramentas/README.md](ferramentas/README.md) — ToolBus, MCP, integrações REST e tools de manipulação de arquivos do SO (`os_arquivo`)
- [memoria_agentica/README.md](memoria_agentica/README.md) — memória agêntica de longo prazo (4 camadas CoALA, EpochDB, dreaming)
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

> Depois do modo full, **crie o super admin** antes de usar a plataforma (veja "0. Criar o usuário principal" abaixo).

### Iniciar a aplicação

```bash
uv run python manage.py runserver 127.0.0.1:8000
```

Acesse:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/admin/
- http://127.0.0.1:8000/compresa/ (direitos do titular LGPD)

> Para uma experiência guiada passo a passo, veja [docs/setup-leigo/README.md](docs/setup-leigo/README.md).

---

## Primeiros passos

### 0. Criar o primeiro super user (setup inicial)

> **Versão 1 — Divulgação (tudo completo):** a forma mais fácil de começar é pelo **navegador**. Na primeira inicialização, sem nenhum super user cadastrado, o sistema redireciona automaticamente para `/super-admin/primeiro-acesso/` onde você cria o primeiro usuário admin e o primeiro tenant sem usar o terminal. Depois disso, acesse `/admin/` (Django) e `/super-admin/` (portal de tenants e super users).

#### Caminho A — Via navegador (recomendado para não técnicos)

```bash
# 1) aplicar migrações
uv run python manage.py migrate

# 2) iniciar o servidor
uv run python manage.py runserver 127.0.0.1:8000
```

Acesse http://127.0.0.1:8000/ — você será direcionado para o **Primeiro Acesso**. Preencha:
- Nome da empresa e primeiro departamento
- Usuário (login), e-mail, nome completo e senha do primeiro super user
- Marque o termo de ciência de que **não há reset de senha** para este primeiro super user

Após criar, faça login e comece a usar a plataforma.

> **Aviso crítico:** não há reset de senha para o primeiro super user. Guarde a senha em local seguro (gerenciador de senhas, cofre físico). Se perder, não há como recuperar o acesso ao `/super-admin/`.

#### Caminho B — Via CLI (desenvolvimento)

```bash
# 1) aplicar migrações
uv run python manage.py migrate

# 2) criar o super admin (informe usuário, e-mail e senha no prompt interativo)
uv run python manage.py createsuperuser

# 3) (opcional) dados de demonstração — só em dev, nunca em produção
uv run python manage.py seed_demo
```

Credencial de referência (dev): `demo` / `admin123` — Super Admin, tenant "Empresa Demo" (sem chave LLM).

---

### 1. Produção (modo completo, Docker + PostgreSQL)

O mesmo fluxo de setup inicial funciona em produção: após subir o stack, acesse a URL da aplicação e crie o primeiro super user pelo navegador em `/super-admin/primeiro-acesso/`.

#### Antes de subir em produção

Crie o `.env` a partir do modelo de produção e ajuste **todos** os valores marcados:

```bash
cp .env.producao .env
$EDITOR .env
```

Valores obrigatórios em produção:

- `DJANGO_SECRET_KEY`: chave real com 50+ caracteres (`python -c "import secrets; print(secrets.token_urlsafe(64))"`)
- `DEBUG=False`
- `ALLOWED_HOSTS`: seus domínios, **sem** curinga (`*`)
- `POSTGRES_PASSWORD`: senha forte (não use `harness` / `postgres` / exemplo)
- `VAULT_MODE=hashicorp` + `VAULT_ADDR` + `VAULT_TOKEN` (o modo `mock` é recusado no boot)
- `SANDBOX_PROVIDER`: deixe vazio (desativado) ou use provedor efêmero (e2b/daytona). `docker` não é aceito em produção.

#### Comandos de deploy em produção

```bash
# 1) build da imagem com a tag do release
HARNESS_VERSION=0.2.0 docker compose build app

# 2) subir só o banco e rodar as migrações (janela única, antes de qualquer tráfego)
docker compose up -d postgres
docker compose run --rm migrate

# 3) subir a stack completa
docker compose up -d app celery celery-beat

# 4) verificar o health
curl -s http://127.0.0.1:8000/health/   # {"status":"ok","versao":"0.2.0",...}

# 5) criar o primeiro super user pelo navegador
#    Acesse: https://seu-dominio.com/super-admin/primeiro-acesso/
```

O super admin acessa `/admin/` (Django) e `/super-admin/` (portal de tenants e super users da plataforma). Do portal `/super-admin/super-users/novo/` você cria outros super users e atribui tenants.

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

### 3. Configurar LLM (BYOK)

1. Acesse Configurações → LLM
2. Escolha um provedor (OpenAI, Anthropic, etc.)
3. Configure a chave de API via Vault
4. Teste a conexão

### 4. Monitorar

1. Acesse a auditoria
2. Revise logs, custo e aprovações
3. Valide o cumprimento de regras e compliance

---

## Stack tecnica

| Camada | Tecnologia |
|--------|-----------|
| Runtime | Python 3.13+ / Django 5.x |
| Orquestração | LangGraph |
| Banco relacional | PostgreSQL |
| Analítica local | DuckDB |
| RAG (vetor + grafo) | EpochDB (serviço `epochdb`, mesma imagem) |
| Fila | Redis + Celery |
| LLM | múltiplos provedores com BYOK |
| Ferramentas | MCP + REST + plugins |
| Observabilidade | OpenTelemetry + Phoenix (traces de LLM sem prompt/resposta) |
| Compliance | Rotinas LGPD/PL 2338 (anonimização, retenção por tenant, DPIA) — **sem certificação externa** |
| Segurança HTTP | HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy |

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

# criar dados demo
uv run python manage.py seed_demo

# iniciar servidor
uv run python manage.py runserver 127.0.0.1:8000

# subir stack completa (Docker)
docker compose -f docker-compose.yml -f docker-compose.dev.yml up -d postgres redis phoenix
```

---

## Estrutura de Pastas

```
harness_base_pme/
├── multi_tenant/              # tenants, departamentos, funcionarios, níveis de governança
├── billing_byok/              # planos, faturas, BYOK, roteador LLM
│   └── services/              #   gatekeeper, roteador, vault, cache
├── agente_runtime/            # templates, sessoes, grafo ReAct
│   ├── grafo/                 #   runtime, react_loop, checkpointer
│   ├── especificacao/         #   spec parsing
│   └── seguranca/             #   anti_runaway, observador_custo
├── skills/                    # skills reutilizaveis, creator, analyzer, bundles
├── ferramentas/               # MCP, ToolBus, RestToolConfig, MCP Presets
├── mcp_hub/                   # marketplace MCP, presets, ativacao
├── rag/                       # RAG (EpochDB: vetor + triplas de grafo)
├── memoria/                   # memoria episodica e RAG lexical (curto prazo)
├── memoria_agentica/          # memoria agêntica de longo prazo (4 camadas CoALA, EpochDB, dreaming)
│   ├── models.py              #   ConfiguracaoMemoria, MemoriaNota, DreamingJob, SessaoMemoria
│   ├── services/              #   EpochAdapter, WorkingMemory, MemoriaService, rate_limit, file_lock
│   ├── camadas/               #   Working, Episodic, Semantic, Procedural
│   ├── tasks.py               #   dreaming_run (Celery)
│   ├── benchmarks/            #   LoCoMo, PersonaMem, LongMemEval
│   └── views.py               #   configuracao, listagem, revisao de dreaming
├── contexto/                  # pipeline de contexto e compactacao
├── a2a_hub/                   # Agent-to-Agent protocol
├── interface_no_code/         # designer no-code, chat, inbox, portal LGPD (/compresa/)
├── agent_designer/            # agendamento, auditoria, chat-teste
├── auditoria/                 # dashboard de auditoria, timeline, score
├── permissoes/                # sandbox, RBAC, eventos de seguranca
├── verificacao/               # verificacao de artefatos
├── plugin/                    # sistema de plugins
├── observabilidade/           # OTEL, compliance (anonimizacao/retencao), evals, classificacao de risco
├── super_admin/               # gerenciamento de tenants
├── harness_base_pme/          # nucleo Django (settings, urls, celery, versao)
├── docs/                      # documentacao adicional
│   ├── governanca/            #   política de IA, escopo SGIA, gestão de risco, LGPD, PL 2338, ISO 42001
│   ├── rag/                   #   documentação detalhada do RAG
│   ├── compliance.md          #   conformidade LGPD + PL 2338/2023
│   ├── observabilidade.md     #   arquitetura de observabilidade
│   ├── operacao.md            #   backup, restore, rollback, upgrade, retenção
│   ├── distribuicao.md        #   deploy de produção (Docker)
│   └── setup-leigo/           #   onboarding guiado para instalação
├── docker-compose.yml         # Postgres, Redis, EpochDB, Phoenix, Celery
├── pyproject.toml             # dependencias (uv)
└── .env.example               # template de variaveis
```

---

## Documentacao Adicional

- [docs/compliance.md](docs/compliance.md) — conformidade LGPD + PL 2338/2023
- [docs/observabilidade.md](docs/observabilidade.md) — arquitetura de observabilidade
- [docs/operacao.md](docs/operacao.md) — backup, restore, rollback, upgrade e retenção
- [docs/distribuicao.md](docs/distribuicao.md) — deploy de produção (Docker)
- [plugin/README.md](plugin/README.md) — sistema de plugins
- [prd-harness-base-v2.md](prd-harness-base-v2.md) — Product Requirements Document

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
├── multi_tenant/              # tenants, departamentos, funcionarios, níveis de governança
├── billing_byok/              # planos, faturas, BYOK, roteador LLM
│   └── services/              #   gatekeeper, roteador, vault, cache
├── agente_runtime/            # templates, sessoes, grafo ReAct
│   ├── grafo/                 #   runtime, react_loop, checkpointer
│   ├── especificacao/         #   spec parsing
│   └── seguranca/             #   anti_runaway, observador_custo
├── skills/                    # skills reutilizaveis, creator, analyzer, bundles
├── ferramentas/               # MCP, ToolBus, RestToolConfig, MCP Presets
├── mcp_hub/                   # marketplace MCP, presets, ativacao
├── rag/                       # RAG (EpochDB: vetor + triplas de grafo)
├── memoria/                   # memoria episodica e RAG lexical (curto prazo)
├── memoria_agentica/          # memoria agêntica de longo prazo (4 camadas CoALA, EpochDB, dreaming)
│   ├── models.py              #   ConfiguracaoMemoria, MemoriaNota, DreamingJob, SessaoMemoria
│   ├── services/              #   EpochAdapter, WorkingMemory, MemoriaService, rate_limit, file_lock
│   ├── camadas/               #   Working, Episodic, Semantic, Procedural
│   ├── tasks.py               #   dreaming_run (Celery)
│   ├── benchmarks/            #   LoCoMo, PersonaMem, LongMemEval
│   └── views.py               #   configuracao, listagem, revisao de dreaming
├── contexto/                  # pipeline de contexto e compactacao
├── a2a_hub/                   # Agent-to-Agent protocol
├── interface_no_code/         # designer no-code, chat, inbox, portal LGPD (/compresa/)
├── agent_designer/            # agendamento, auditoria, chat-teste
├── auditoria/                 # dashboard de auditoria, timeline, score
├── permissoes/                # sandbox, RBAC, eventos de seguranca
├── verificacao/               # verificacao de artefatos
├── plugin/                    # sistema de plugins
├── observabilidade/           # OTEL, compliance (anonimizacao/retencao), evals, classificacao de risco
├── super_admin/               # gerenciamento de tenants
├── harness_base_pme/          # nucleo Django (settings, urls, celery, versao)
├── docs/                      # documentacao adicional
│   ├── governanca/            #   política de IA, escopo SGIA, gestão de risco, LGPD, PL 2338, ISO 42001
│   ├── rag/                   #   documentação detalhada do RAG
│   ├── compliance.md          #   conformidade LGPD + PL 2338/2023
│   ├── observabilidade.md     #   arquitetura de observabilidade
│   ├── operacao.md            #   backup, restore, rollback, upgrade e retenção
│   ├── distribuicao.md        #   deploy de produção (Docker)
│   └── setup-leigo/           #   onboarding guiado para instalação
├── docker-compose.yml         # Postgres, Redis, EpochDB, Phoenix, Celery
├── pyproject.toml             # dependencias (uv)
└── .env.example               # template de variaveis
```

---

**Estado atual:** 18 apps | 1.380+ testes | 17 provedores LLM | 42 presets MCP | Feature 008 concluída (correções 2.0: 36/36) | Feature 009 concluída (EpochDB) | Governança de IA implementada

---

> O sistema está funcional para a fase operacional atual: governança, fila de aprovação, visibilidade executiva e regressão validada. As pendências restantes continuam focadas em expansão de capacidades e conexões externas, não em correções de base.