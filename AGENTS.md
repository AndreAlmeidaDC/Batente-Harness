# Harness Base PME

> Plataforma multi-tenant de agentes no-code.

## Feature 003: Motor de Agentes

**Status:** Fase 8 em andamento (Trace Completo + Sanfona + Logs de Auditoria)
**Testes:** 254/254 passando
**Migrations:** Todas aplicadas (incl. 0016_add_subject_to_session)

### Apps

- `agente_runtime/` — Grafo de execucao, sessions, especificacao
- `billing_byok/` — Provedores LLM (13), BYOK, billing
- `ferramentas/` — MCP, ToolBus, RestToolConfig, MCP Presets
- `interface_no_code/` — UI no-code, designer, wizard, configuracoes
- `multi_tenant/` — Tenant, Department, Employee, GovernanceLevel
- `skills/` — Skills reutilizaveis, analyzer, creator, bundles
- `context_pipeline/` — RAG e contexto
- `memory_rag/` — Memoria e vetores
- `auditoria/` — Dashboard de auditoria, timeline, grafo, score de conformidade (LGPD + PL 2338)
- `observabilidade/` — Metricas, compliance (anonimizacao/retencao), evals, classificacao de risco

### Fase 7 — Melhorias do Sistema

| Modulo | Acoes | Status |
|--------|-------|--------|
| 7.1 LLM Providers | T046-T050 | 13 providers, 51 testes |
| 7.2 GovernanceLevel | T051-T055 | FK Employee, 11 testes |
| 7.3 MCP Presets | T056-T061 | 42 presets (incl. 3 verticais BR), 11 testes |
| 7.4 Tools REST | T062-T067 | CRUD + teste, 7 testes |
| 7.5 Wizard Agente | T068-T073 | 4 etapas, 6 testes |
| 7.6 Skills Invisiveis | T074-T079 | Wizard creator, 6 testes |
| 7.7 Configuracoes | T080-T084 | Pagina consolidada, 5 testes |
| 7.8 UX Melhorias | T091-T098 | Chat, Dashboard, Governanca, MCP |
| 7.9 Chat Profissional | T099-T105 | Retry, RAG, Logs, Input fluido |

### Fase 7.9 — Chat Profissional (Detalhes)

| Componente | Melhoria | Arquivos |
|------------|----------|----------|
| Chat Input | Input fluido estilo opencode, Enter envia, Shift+Enter nova linha | `chat_agente.html` |
| Chat Polling | Polling 2s com barra de processamento animada | `chat_agente.html` |
| Chat Markdown | Renderer customizado, strip de system prompt, CSS limpo | `chat_agente.html` |
| Chat Retry | Botao "Tentar Novamente" quando sessao falha | `views.py:514-545`, `urls.py:20` |
| Chat Erro | Mensagem amigavel para erros transitorios | `chat_agente.html:206-230` |
| Sessao Async | `transaction.on_commit` para redirect imediato | `views.py:448,506` |
| System Prompt | Filtrado do chat (nao aparece ao usuario) | `react_loop.py:683`, `views.py:468` |
| RAG Conectado | Contexto vetorial injetado no system message | `react_loop.py:420-435` |
| Retry LLM | 3 tentativas com backoff para erros 503/429/500 | `react_loop.py:74-118` |
| Gatekeeper | Simplificado: so verifica tenant ativo | `gatekeeper.py:32-47` |

### Fase 8 — Chat Profissional: Trace Completo + Sanfona + Auditoria

| Modulo | Acoes | Status |
|--------|-------|--------|
| 8.1 System Prompt Limpo | T122 | Remover agendamentos do system prompt |
| 8.2 live_status no Grafo | T106-T111 | Steps de cada etapa do ciclo react |
| 8.3 Steps de Trace | T116-T121 | RAG, LLM, Tool, Gate, serializacao |
| 8.4 Endpoint AJAX | T108 | `/chat/<id>/ajax/` para polling JSON |
| 8.5 Frontend Sanfona | T109-T110 | Polling JSON + accordion por mensagem |
| 8.6 Formatacao | T112-T115 | highlight.js, CSS, botao copiar |
| 8.7 Logs Celery | T120 | Inicio/fim com duracao |

### Fase 8 — Trace Completo (Detalhes)

| Componente | Descricao | Arquivos |
|------------|-----------|----------|
| live_status | Campo no state_data com steps de cada etapa do ciclo react | `react_loop.py` |
| Steps de Input | Registro do input do usuario | `react_loop.py` |
| Steps de Guardrail Pre | Gatekeeper, observador_custo, tool_allowlist | `react_loop.py` |
| Steps de RAG | Recuperacao de contexto com duracao e chars | `react_loop.py` |
| Steps de Prompt Assembly | Secoes do system prompt montadas | `react_loop.py` |
| Steps de LLM | Modelo, duracao, tokens, tool_calls, thinking | `react_loop.py` |
| Steps de Tool | Nome, args, duracao, resultado | `react_loop.py` |
| Steps de Gate | Aprovacao/rejeicao de tools mutaveis | `react_loop.py` |
| Steps de Guardrail Post | Verificacao de artifacto, validacao de requisitos | `react_loop.py` |
| Steps de Output | Preview da resposta final | `react_loop.py` |
| Sanfona | Accordion `<details>` por mensagem do assistente | `chat_agente.html` |
| Endpoint AJAX | JSON com live_status para polling | `views.py`, `urls.py` |
| Polling JSON | JS busca JSON em vez de HTML completo | `chat_agente.html` |

### Fase 7.8 — Melhorias de UX (Detalhes)

| Componente | Melhoria | Arquivos |
|------------|----------|----------|
| Chat | Campo assunto, session ID, markdown, polling | `chat_agente.html`, `views.py:413-505` |
| Dashboard | Tokens por modelo, 6 KPIs, 10 atividades | `home.html`, `views.py:169-365` |
| Governanca | Caixa explicativa, niveis UX | `governanca/*.html`, `views_governanca.py` |
| MCP | Campo pesquisa proporcional | `mcp_lista.html` |
| Painel | Correcao erro Sum | `views_painel.py` |

### Logs — Sistema de Acompanhamento

#### Formato Legivel (Desenvolvimento)

O sistema de logs usa cores ANSI e icones para facilitar a leitura:

| Icone | Categoria | Cor |
|-------|-----------|-----|
| 🤖 | LLM / Agente | Ciano |
| 🔧 | Ferramentas | Amarelo |
| 📁 | Sessoes | Ciano |
| 🌐 | HTTP | Cinza |
| 🧪 | Celery | Magenta |
| ❌ | Erros | Vermelho |

#### Exemplos de Logs

```bash
# Inicio de sessao
18:09:08 🔧 [tools] Agente 'Analista de Recrutamento' | 12 ferramentas carregadas

# Chamada LLM bem-sucedida
18:09:11 🤖 [S:59f6b430] LLM ok | turno=1 | 3520ms | 2100+890 tokens | custo=$0.0210 | tools=True

# Erro transitorio com retry
18:09:15 🤖 [S:59f6b430] LLM erro transitorio (tentativa 1/3): 503... | retry em 1s

# Fim de sessao
18:09:20 📁 [S:59f6b430] Sessao finalizada: status=RUNNING turno=2

# HTTP compacto
18:09:11 🌐 GET /chat/... 200
18:09:12 🌐 POST /chat/... 302
```

#### Legenda de Status

| Status | Significado |
|--------|-------------|
| `RUNNING` | Sessao em execucao (agente processando) |
| `COMPLETED` | Sessao finalizada com sucesso |
| `FAILED` | Sessao falhou (erro de LLM ou timeout) |
| `WAITING_FOR_APPROVAL` | Aguardando aprovacao humana (tool mutavel) |

#### Legenda de Erros LLM

| Erro | Significado | Acao |
|------|-------------|------|
| `503 UNAVAILABLE` | Modelo sob demanda | Retry automatico (3x) |
| `429 RATE_LIMITED` | Limite de taxa | Retry com backoff |
| `400 INVALID_ARGUMENT` | Erro de formato | Verificar tool calls |
| `timeout` | Tempo esgotado | Retry automatico |

#### Configuracao (dev.py)

```python
LOGGING = {
    "formatters": {
        "readable": {"()": ReadableFormatter},  # Cores + icones
        "json": {"()": JSONFormatter},          # Para auditoria
    },
    "loggers": {
        "httpx": {"level": "WARNING"},      # Reduzir ruido HTTP
        "django.server": {"level": "WARNING"},
        "celery.app.trace": {"level": "WARNING"},
    },
}
```

### Arquivos Principais

- `_reversa_forward/003-motor-de-agentes/actions.md` — 90 acoes
- `_reversa_sdd/sdd/` — 9 specs SDD
- `_reversa_sdd/prd.md` — PRD greenfield anchor
- `prd-harness-base-v2.md` — PRD completo (atualizado Fase 7.9)

### Comandos Uteis

```bash
# Testes
python -m pytest agente_runtime/tests/ auditoria/tests/ observabilidade/tests/ interface_no_code/tests/ --tb=short

# Migrations
python manage.py makemigrations
python manage.py migrate

# Conformidade LGPD + PL 2338 (agendar diariamente)
& ".venv\Scripts\python.exe" manage.py compliance_run

# Runserver
python manage.py runserver 127.0.0.1:8000

# Ver logs em tempo real
tail -f logs/harness.log
```

### Credenciais

- Login: `demo` / `admin123` (Super Admin)
- Tenant: "Empresa Demo" (sem chave LLM)
- Servidor: `127.0.0.1:8000`
