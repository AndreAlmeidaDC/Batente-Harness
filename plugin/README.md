# App Plugin - Harness Base PME

Sistema de plugins para o Harness Base PME. Compatível com plugins do Claude Code e formato nativo. Todas as ações de plugins são registradas em PluginAuditLog (LGPD/PL 2338).

**Conecta com:** agente_runtime (ferramentas, skills), multi_tenant (tenant isolation)

**Segurança e governança:**
- PluginAuditLog registra todas as ações (install, activate, deactivate, uninstall)
- Plugins ativados por tenant com herança departamento/agente
- Isolamento: plugins de terceiros não acessam dados de outros tenants
- Tools de plugins podem exigir aprovação humana (gate)
- Sandboxes isolados para execução de tools de plugins

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e habilita plugins e adaptação de ecossistemas externos.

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

## Visão Geral

O app `plugin` permite instalar, ativar e gerenciar plugins que estendem as capacidades dos agentes. Plugins podem fornecer **tools**, **skills**, **hooks** e **servidores MCP**.

## Estrutura

```
plugin/
├── models.py                  # Plugin, PluginComponent, PluginTenantConfig, PluginAuditLog
├── views.py                   # Views CRUD e API
├── urls.py                    # URLs
├── admin.py                   # Admin Django
├── services/
│   ├── claude_adapter.py      # Adapter para plugins Claude Code
│   ├── plugin_registry.py     # Registry central (install/activate/deactivate)
│   └── plugin_loader.py       # Carrega tools em runtime
├── templates/
│   └── plugin/
│       ├── plugin_list.html
│       └── plugin_detail.html
├── migrations/
│   ├── 0001_initial.py
│   └── 0002_tool_config_component.py
├── nativos/                   # Plugins embarcados com o sistema
│   └── data_scientist/        # Motor analítico (DuckDB, LGPD, sandbox)
│       ├── manifest.json
│       ├── SKILL.md
│       ├── tools/             # ingestir, perfilar, limpar, anonimizar...
│       ├── tratamento/        # patterns, profiler, cleaner, anonymizer...
│       └── tests/             # 115 testes
├── instalados/                # Plugins instalados por usuários (futuro)
└── tests/
    ├── test_models.py
    └── test_adapter.py
```

## Models

### Plugin
Modelo principal que representa um plugin instalado.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| `name` | CharField | Nome único do plugin |
| `version` | CharField | Versão semântica (ex: 1.0.0) |
| `status` | CharField | INSTALLED / ACTIVE / INACTIVE / ERROR |
| `is_enabled` | BooleanField | Habilitado globalmente |
| `manifest_json` | JSONField | Manifest.json original |

### PluginComponent
Componentes que compõem um plugin.

| Tipo | Descrição | Config |
|------|-----------|--------|
| `skill` | Skill (SKILL.md) | `skill_path` |
| `tool` | Tool Python | `tool_config` (module, function, schema) |
| `hook` | Hook de evento | `hook_event` |
| `mcp_server` | Servidor MCP | `mcp_config` |
| `agent` | Agente | `config` |
| `command` | Comando | `config` |

### PluginTenantConfig
Ativação de um plugin por tenant/departamento.

### PluginAuditLog
Log de auditoria para ações de plugins (LGPD/PL 2338).

## Uso

### Instalar um Plugin

```python
from plugin.services.plugin_registry import plugin_registry

success, message = plugin_registry.install_plugin("/path/to/plugin", source="claude_code")
```

### Ativar um Plugin para Tenant

```python
success, message = plugin_registry.activate_plugin(
    "plugin-name",
    tenant_id=1,
    department_id=None,  # Opcional
)
```

### Desativar um Plugin

```python
success, message = plugin_registry.deactivate_plugin("plugin-name", tenant_id=1)
```

### Listar Plugins Ativos

```python
plugins = plugin_registry.get_active_plugins(tenant_id=1)
```

### Obter Tools de Plugins Ativos

```python
from plugin.services.plugin_loader import plugin_tool_loader

tools = plugin_tool_loader.get_plugin_tools(tenant_id=1, department_id=None)
```

### Obter SKILL.md de Plugins Ativos

```python
skills = plugin_tool_loader.get_plugin_skills_content(tenant_id=1, department_id=None)
```

## Formato do Plugin

### Formato Claude Code (compatível)

```
my-plugin/
├── manifest.json (ou .claude-plugin/plugin.json)
├── skills/
│   └── my-skill/
│       └── SKILL.md
├── tools/
│   └── my_tool.py
├── hooks/
│   └── hooks.json
└── .mcp.json
```

### Formato Nativo (recomendado)

```
meu-plugin/
├── manifest.json
├── SKILL.md
├── tools/
│   ├── tool_a.py
│   └── tool_b.py
├── tratamento/  (ou outros módulos)
└── tests/
```

### manifest.json

```json
{
  "name": "meu-plugin",
  "version": "1.0.0",
  "description": "Descrição do plugin",
  "author": "nome-do-autor",
  "license": "MIT",
  "harness_min_version": "0.1.0",
  "components": {
    "skills": ["nome-da-skill"],
    "tools": ["tool_a", "tool_b"]
  }
}
```

### tool_config (PluginComponent)

Para tools Python, o `tool_config` deve conter:

```json
{
  "module": "plugin.nativos.meu_plugin.tools.tool_a",
  "function": "tool_a",
  "nome": "plugin_meu_plugin_tool_a",
  "descricao": "Descrição da tool",
  "schema": {
    "param1": {"type": "str", "description": "Parâmetro 1"},
    "param2": {"type": "int", "description": "Parâmetro 2", "default": 10}
  }
}
```

## Integração com o Runtime

### montar_tools()

A função `montar_tools()` em `agente_runtime/ferramentas.py` carrega automaticamente:

1. **ToolBus** — ferramentas built-in do sistema
2. **REST tools** — ferramentas configuradas no tenant
3. **Plugin tools** — tools dos plugins ativos
4. **MCP tools** — servidores MCP vinculados ao agente

### compilar_skills()

A função `compilar_skills()` em `skills/business.py` inclui automaticamente:

1. Skills da hierarquia (empresa → departamento → agente)
2. **Skills de plugins ativos** (escopo "plugin")

## URLs

| URL | Descrição |
|-----|-----------|
| `/plugins/` | Lista de plugins |
| `/plugins/<uuid>/` | Detalhes do plugin |
| `/plugins/install/` | Instalar plugin |
| `/plugins/<uuid>/activate/` | Ativar plugin |
| `/plugins/<uuid>/deactivate/` | Desativar plugin |
| `/plugins/<uuid>/uninstall/` | Desinstalar plugin |
| `/plugins/audit/` | Logs de auditoria |
| `/plugins/api/skills/` | API de skills ativas |

## Testes

```bash
# Testes do app plugin (requer Django)
python -m pytest plugin/tests/ -v

# Testes do plugin data-scientist (isolado, sem Django)
cd plugin/nativos/data_scientist
python -m pytest tests/ -v
```

## Conformidade

- **LGPD/PL 2338**: Todas as ações de plugins são registradas em `PluginAuditLog`
- **Multi-tenancy**: Plugins são ativados por tenant com herança departamento/agente
- **Isolamento**: Plugins de terceiros não acessam dados de outros tenants
- **Auto-approval**: Plugins podem ter tools que exigem aprovação humana

## Adicionar um Plugin Nativo

```bash
# 1. Criar diretório
mkdir -p plugin/nativos/meu_plugin/tools

# 2. Criar manifest.json
cat > plugin/nativos/meu_plugin/manifest.json << 'EOF'
{
  "name": "meu-plugin",
  "version": "1.0.0",
  "description": "Meu plugin",
  "components": {
    "tools": ["minha_tool"]
  }
}
EOF

# 3. Criar tool
cat > plugin/nativos/meu_plugin/tools/minha_tool.py << 'EOF'
def minha_tool(param1: str) -> dict:
    """Minha tool personalizada."""
    return {"sucesso": True, "resultado": param1}
EOF

# 4. Criar __init__.py
touch plugin/nativos/meu_plugin/__init__.py
touch plugin/nativos/meu_plugin/tools/__init__.py
```

## Próximos Passos

- [ ] Marketplace de plugins
- [ ] Hot-reload de plugins
- [ ] Hooks dispatcher (PostToolUse, PreToolCall)
- [ ] Integração plugin MCP → bridge_mcp.py
- [ ] Sandboxes isolados (Firecracker/Docker)
