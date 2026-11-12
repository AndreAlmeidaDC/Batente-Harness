# ferramentas

> MCP connectors, REST tools, ToolBus e logs de chamada de ferramentas. Controle de aprovação para tools mutáveis.

**Conecta com:** agente_runtime (AgentTemplate.mcp_servers), mcp_hub (presets)

**Segurança e governança:**
- Gates de aprovação para tools mutáveis (exportação, exclusão, escrita)
- Tool allowlist por agente
- ToolCallLog para auditoria de chamadas
- Requisição de aprovação humana antes de executar ações mutáveis
- Verificação de artefato após execução

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita ferramentas MCP, ToolBus e integrações REST.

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
┌─────────────────────────────────────────────────────┐
│                  ToolBus                             │
│           (registro central de ferramentas)          │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────┐│
│  │McpServer     │  │RestTool      │  │Determinist.││
│  │Connector     │  │Config        │  │Tools (6)   ││
│  │(STDIO/SSE/  │  │(GET/POST/    │  │(data/hora, ││
│  │ Streamable)  │  │ PUT/PATCH/   │  │ calculo,   ││
│  │              │  │ DELETE)      │  │ formatacao)││
│  └──────────────┘  └──────────────┘  └────────────┘│
└─────────────────────────────────────────────────────┘
```

---

## Modelos

### McpServerConnector

Conexao com um servidor MCP externo configurado pelo supervisor.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant (nullable) |
| `department` | FK -> Department | Departamento |
| `name` | CharField | Nome do connector |
| `transport_type` | Choice | STDIO / SSE / STREAMABLE_HTTP |
| `command` | CharField | Comando (STDIO) |
| `args` | JSONField | Argumentos |
| `endpoint_url` | CharField | URL (SSE/HTTP) |
| `is_active` | BooleanField | Ativo |

### McpPreset

Template pre-configurado de servidor MCP para instalacao rapida.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `nome` | CharField | Nome do preset |
| `descricao` | TextField | Descricao |
| `categoria` | Choice | 15 categorias (incl. fiscal/juridico/agro BR) |
| `transport_type` | Choice | STDIO / SSE / STREAMABLE_HTTP |
| `command` | CharField | Comando |
| `args` | JSONField | Argumentos |
| `requires_api_key` | BooleanField | Requer chave de API |
| `api_key_env_var` | CharField | Variavel de ambiente da chave |

### ToolCallLog

Log de chamadas de ferramentas para auditoria.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `session` | FK -> AgentSession | Sessao |
| `tool_name` | CharField | Nome da ferramenta |
| `args` | JSONField | Argumentos |
| `result_summary` | TextField | Resumo do resultado |
| `status` | CharField | Status |
| `duration_ms` | PositiveInt | Duracao |

### RestToolConfig

Ferramenta REST configurada via UI no-code.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `nome` | CharField | Nome |
| `method` | Choice | GET / POST / PUT / PATCH / DELETE |
| `url` | URLField | URL do endpoint |
| `headers` | JSONField | Headers HTTP |
| `body_template` | TextField | Template do body |
| `auth_type` | Choice | none / api_key / bearer / oauth2 |
| `requer_aprovacao` | BooleanField | Requer aprovacao humana |
| `is_active` | BooleanField | Ativo |

---

## Tools Deterministicas (6 built-in)

| Tool | Descricao |
|------|-----------|
| `data_hora` | Data e hora atual |
| `calculo` | Expressao matematica |
| `formatacao` | Formatacao de texto |
| `validacao` | Validacao de dados |
| `concatenacao` | Concatenacao de strings |
| `json_parse` | Parsing de JSON |

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| agente_runtime | AgentTemplate.mcp_servers -> McpServerConnector |
| mcp_hub | McpPreset -> McpServerConnector (ativação) |
| interface_no_code | Tools REST CRUD |

---

## Testes

```powershell
uv run python -m pytest ferramentas/tests/ -v
```
