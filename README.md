# Batente

> Plataforma multi-tenant de agentes de IA no-code para PMEs brasileiras — com governança de IA, conformidade LGPD/PL 2338 e ISO/IEC 42001:2023.

**Slogan oficial:** IA que pega no Batente  
**Slogan informal:** Bora pro batente!

**v0.2.0** | Python 3.13+ | Django 5.x | LangGraph | PostgreSQL + EpochDB (RAG) + DuckDB  
**Status:** Fase 008 concluída (correções 2.0: 36/36) | Feature 009 concluída (EpochDB) | Governança implementada

---

## O que é o Batente

O **Batente** é uma plataforma para empresas de pequeno e médio porte criar, operar e governar agentes de IA sem depender de conhecimento técnico profundo em infraestrutura, prompts ou automação.

Cada empresa (tenant) acessa seu próprio **Batente da Empresa <nome-da-empresa>**, com isolamento rígido de dados entre tenants. Dentro de um tenant, você cria departamentos, funcionários e agentes de IA, e gerencia tudo por uma interface no-code.

### O que você pode fazer com o Batente

| Ação | Onde fazer | O que acontece |
|------|-----------|----------------|
| **Criar um agente** | Designer no-code → Criar Agente | Define persona, objetivos, skills, modelo LLM e ferramentas. Ao salvar, você **coloca o agente no batente**. |
| **Ativar o batente de um agente** | Designer → Agendamentos / Tarefas do Batente | Liga o agente para executar tarefas rotineiras automaticamente. |
| **Ver tarefas do Batente** | Agendamentos → Tarefas do Batente de <agente> | Lista as automações agendadas (diárias, por e-mail, webhook ou manual). |
| **Orquestrar agentes** | Orquestração do Batente | Monta workflows multi-agente onde vários agentes trabalham juntos no batente. |
| **Conversar com agentes** | Chat | O funcionário interage com o agente via chat; o agente executa LLM → Gate → Tool → Verificação → Resposta. |
| **Aprovar ações mutáveis** | Inbox de aprovação | Quando um agente quer fazer algo que altera dados (ex: enviar e-mail), um humano aprova ou rejeita. |
| **Gerenciar a empresa** | Super Admin → Portal | Cria tenants, super users e departamentos. Cada tenant é um **Batente da Empresa** independente. |
| **Conformidade e LGPD** | Portal LGPD (`/compresa/`) | Confirmação, exportação, correção e eliminação de dados do titular. |

---

## Fluxo de funcionamento

```text
Supervisor cria agente no Batente
       ↓
Define persona, objetivos e ferramentas
       ↓
Coloca o agente no batente (ativa)
       ↓
Funcionário usa o chat ou agenda tarefas
       ↓
Agente executa: LLM → Gate → Tool → Verificação → Resposta
       ↓
Sessão, custo e auditoria ficam registrados (trilha imutável)
```

---

## Primeiros passos

### 1. Criar o primeiro super user (setup inicial)

Na primeira inicialização, sem nenhum super user cadastrado, o sistema redireciona para o **Primeiro Acesso** (`/super-admin/primeiro-acesso/`). Preencha:

- Nome da empresa e primeiro departamento
- Usuário (login), e-mail, nome completo e senha do primeiro super user
- Termo de ciência de que **não há reset de senha** para este primeiro super user

> **Aviso crítico:** não há reset de senha para o primeiro super user. Guarde a senha em local seguro (gerenciador de senhas, cofre físico). Se perder, não há como recuperar o acesso ao `/super-admin/`.

Credencial de referência (dev): `demo` / `admin123` — Super Admin, tenant "Empresa Demo" (sem chave LLM).

### 2. Fazer login

Acesse a tela de login. Você verá a marca do Batente com o slogan **IA que pega no Batente**. Entre com suas credenciais para acessar o **Batente da Empresa <sua-empresa>**.

### 3. Criar seu primeiro agente

1. Acesse o Designer no-code
2. Clique em "Criar Agente Humanizado"
3. Preencha: nome, papel/cargo, departamento, funcionário dono
4. Defina DNA da personalidade (formal/casual, analógico/criativo, direto/empático)
5. Cole uma amostra de tom de voz
6. Escolha o modelo LLM, skills do catálogo, conectores MCP e ferramentas REST
7. Clique em **"Salvar e colocar no batente"**

### 4. Criar tarefas do Batente (automações)

1. Acesse Agendamentos → Tarefas do Batente
2. Clique em "Nova tarefa do Batente"
3. Defina nome, gatilho (temporizador, e-mail, webhook ou manual)
4. Escreva a instrução para a sessão
5. Clique em **"Colocar no batente"**

### 5. Configurar LLM (BYOK)

1. Acesse Configurações → LLM
2. Escolha um provedor (OpenAI, Anthropic, DeepSeek, Groq, NVIDIA, OpenRouter e outros)
3. Configure a chave de API via Vault (nunca em texto claro)
4. Teste a conexão

---

## Módulos da plataforma e o que cada um faz

| Módulo | O que é | Para que serve |
|--------|---------|----------------|
| `multi_tenant` | Identidade e governança | Tenants, departamentos, funcionários, níveis de governança |
| `agente_runtime` | Motor de agentes | Templates, sessões, loop ReAct, workflows, gates |
| `interface_no_code` | Operação humana | Designer, chat, inbox de aprovação, portal LGPD (`/compresa/`) |
| `agent_designer` | Criação/edição de agentes | Wizard de 4 etapas, agendamentos, auditoria por agente, teste de chat |
| `ferramentas` | ToolBus e integrações | MCP, tools REST, tools determinísticas, sandbox |
| `mcp_hub` | Marketplace MCP | Presets e conectores Model Context Protocol |
| `a2a_hub` | Agente-a-agente | Delegação e comunicação entre agentes |
| `skills` | Skills reutilizáveis | Catálogo, criador, analisador, bundles |
| `billing_byok` | Roteamento LLM | Provedores, BYOK, pricing, Vault de chaves |
| `rag` | Recuperação híbrida | Vetor + grafo sobre EpochDB |
| `memoria` | Memória de sessão | Histórico de conversas (curto prazo) |
| `memoria_agentica` | Memória de longo prazo | 4 camadas CoALA (trabalhando, episódica, semântica, procedural) |
| `contexto` | Pipeline de contexto | Compactação de contexto para limites de tokens |
| `permissoes` | Segurança | RBAC, sandbox, eventos de segurança |
| `verificacao` | Validação | Verificação de artefatos e requisitos |
| `plugin` | Plugins | Adaptação de ecossistemas externos |
| `auditoria` | Auditoria | Dashboard, timeline, score de conformidade |
| `observabilidade` | Observabilidade | OpenTelemetry, métricas de custo, compliance (LGPD/PL 2338) |
| `super_admin` | Administração | Gestão de tenants e super users |

---

## Documentação de governança e compliance

A documentação de governança está organizada em [`docs/governanca/`](docs/governanca/). Leia antes de colocar o sistema em produção.

| Documento | Descrição | Norma |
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

## Stack técnica

| Camada | Tecnologia |
|--------|-----------|
| Runtime | Python 3.13+ / Django 5.x |
| Orquestração | LangGraph |
| Banco relacional | PostgreSQL |
| Analítica local | DuckDB |
| RAG (vetor + grafo) | EpochDB (serviço `epochdb`, mesma imagem do app) |
| Fila | Redis + Celery |
| LLM | Múltiplos provedores com BYOK |
| Ferramentas | MCP + REST + plugins |
| Observabilidade | OpenTelemetry + Phoenix (traces de LLM sem prompt/resposta) |
| Compliance | Rotinas LGPD/PL 2338 (anonimização, retenção por tenant, DPIA) — **sem certificação externa** |
| Segurança HTTP | HSTS, CSP, X-Frame-Options, X-Content-Type-Options, Referrer-Policy |

---

## Setup rápido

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

> No modo full, o `setup_leigo.sh` constrói automaticamente a imagem da aplicação com `docker compose build app` antes de subir a stack. Isso mantém o ambiente isolado e não depende de imagens públicas em registry externo, atendendo diretrizes de segurança corporativa.
>
> Depois do modo full, **crie o super admin** antes de usar a plataforma (veja "Primeiros passos" acima).

### Iniciar a aplicação

```bash
uv run python manage.py runserver 127.0.0.1:8000
```

Acesse:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/admin/
- http://127.0.0.1:8000/compresa/ (direitos do titular LGPD)

---

## Produção (Docker + PostgreSQL)

```bash
# 1) build da imagem com a tag do release
HARNESS_VERSION=0.2.1 docker compose build app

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

Crie o `.env` a partir do modelo de produção e ajuste todos os valores obrigatórios (`DJANGO_SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `POSTGRES_PASSWORD`, `VAULT_MODE=hashicorp`, etc.).

---

## Comandos úteis

```bash
# Instalar dependências
uv sync

# Criar variáveis de ambiente
cp .env.example .env

# Aplicar migrações
uv run python manage.py migrate

# Criar super admin
uv run python manage.py createsuperuser

# Criar dados demo (apenas dev)
uv run python manage.py seed_demo

# Iniciar servidor
uv run python manage.py runserver 127.0.0.1:8000

# Testes
uv run python -m pytest --tb=short

# Migrations
uv run python manage.py makemigrations
uv run python manage.py migrate

# Shell Django
uv run python manage.py shell

# Seeds
uv run python manage.py seed_demo
uv run python manage.py seed_mcp_presets
uv run python manage.py seed_system_skills

# Compliance (agendar diariamente)
uv run python manage.py compliance_run

# Celery worker (produção)
uv run python -m celery -A harness_base_pme worker -l info
```

---

## Estrutura de pastas

```
harness_base_pme/
├── multi_tenant/              # tenants, departamentos, funcionários, níveis de governança
├── billing_byok/              # planos, faturas, BYOK, roteador LLM
│   └── services/              #   gatekeeper, roteador, vault, cache
├── agente_runtime/            # templates, sessões, grafo ReAct
│   ├── grafo/                 #   runtime, react_loop, checkpointer
│   ├── especificacao/         #   spec parsing
│   └── seguranca/             #   anti_runaway, observador de custo
├── skills/                    # skills reutilizáveis, creator, analyzer, bundles
├── ferramentas/               # MCP, ToolBus, RestToolConfig, MCP Presets
├── mcp_hub/                   # marketplace MCP, presets, ativação
├── rag/                       # RAG (EpochDB: vetor + triplas de grafo)
├── memoria/                   # memória episódica e RAG lexical (curto prazo)
├── memoria_agentica/          # memória agêntica de longo prazo (4 camadas CoALA, EpochDB, dreaming)
├── contexto/                  # pipeline de contexto e compactação
├── a2a_hub/                   # Agent-to-Agent protocol
├── interface_no_code/         # designer no-code, chat, inbox, portal LGPD (/compresa/)
├── agent_designer/            # agendamento, auditoria, chat-teste
├── auditoria/                 # dashboard de auditoria, timeline, score
├── permissoes/                # sandbox, RBAC, eventos de segurança
├── verificacao/               # verificação de artefatos
├── plugin/                    # sistema de plugins
├── observabilidade/           # OTEL, compliance (anonimização/retenção), evals, classificação de risco
├── super_admin/               # gerenciamento de tenants
├── harness_base_pme/          # núcleo Django (settings, urls, celery, versão)
├── docs/                      # documentação adicional
│   ├── governanca/            #   política de IA, escopo SGIA, gestão de risco, LGPD, PL 2338, ISO 42001
│   ├── rag/                   #   documentação detalhada do RAG
│   ├── compliance.md          #   conformidade LGPD + PL 2338/2023
│   ├── observabilidade.md     #   arquitetura de observabilidade
│   ├── operacao.md            #   backup, restore, rollback, upgrade, retenção
│   ├── distribuicao.md        #   deploy de produção (Docker)
│   └── setup-leigo/           #   onboarding guiado para instalação
├── docker-compose.yml         # Postgres, Redis, EpochDB, Phoenix, Celery
├── pyproject.toml             # dependências (uv)
└── .env.example               # template de variáveis
```

---

## Documentação adicional

- [docs/compliance.md](docs/compliance.md) — conformidade LGPD + PL 2338/2023
- [docs/observabilidade.md](docs/observabilidade.md) — arquitetura de observabilidade
- [docs/operacao.md](docs/operacao.md) — backup, restore, rollback, upgrade e retenção
- [docs/distribuicao.md](docs/distribuicao.md) — deploy de produção (Docker)
- [plugin/README.md](plugin/README.md) — sistema de plugins
- [_reversa_sdd/prd/prd-harness-base-v2.md](_reversa_sdd/prd/prd-harness-base-v2.md) — Product Requirements Document

---

## Licenciamento

Este projeto é distribuído sob a GNU General Public License v3.0 (GPLv3).

- O código é open source
- A comunidade pode estudar, usar e adaptar o projeto
- Derivações devem manter a mesma licença GPL
- O projeto não é distribuído como software proprietário fechado

- [LICENSE](LICENSE)
- [docs/licenca.md](docs/licenca.md)

---

**Estado atual:** 18 apps | 1.380+ testes | 17 provedores LLM | 42 presets MCP | Feature 008 concluída (correções 2.0: 36/36) | Feature 009 concluída (EpochDB) | Governança de IA implementada

> O sistema está funcional para a fase operacional atual: governança, fila de aprovação, visibilidade executiva e regressão validada. As pendências restantes continuam focadas em expansão de capacidades e conexões externas, não em correções de base.