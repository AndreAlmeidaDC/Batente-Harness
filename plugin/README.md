# App Plugin - Harness Base PME

Sistema de plugins para o Harness Base PME, compatível com plugins do Claude Code.

## Visão Geral

O app `plugin` permite instalar, ativar e gerenciar plugins de ecossistemas externos (Claude Code, DeepSeek) no Harness Base PME. A primeira entrega foca em plugins simples do Claude Code (manifest.json + skills).

## Estrutura

```
plugin/
├── models.py              # Plugin, PluginComponent, PluginTenantConfig, PluginAuditLog
├── views.py               # Views CRUD e API
├── urls.py                # URLs
├── admin.py               # Admin Django
├── services/
│   ├── claude_adapter.py  # Adapter para plugins Claude Code
│   └── plugin_registry.py # Registry central de plugins
├── templates/
│   └── plugin/
│       ├── plugin_list.html
│       └── plugin_detail.html
└── tests/
    ├── test_models.py
    └── test_adapter.py
```

## Models

### Plugin
Modelo principal que representa um plugin instalado.

Campos principais:
- `name`: Nome único do plugin
- `version`: Versão semântica
- `status`: INSTALLED, ACTIVE, INACTIVE, ERROR
- `manifest_json`: Manifest.json original do Claude Code

### PluginComponent
Componentes que compõem um plugin (skills, hooks, mcp_servers).

### PluginTenantConfig
Configuração de um plugin por tenant (ativação, config custom).

### PluginAuditLog
Log de auditoria para ações de plugins.

## Uso

### Instalar um Plugin

```python
from plugin.services.plugin_registry import plugin_registry

success, message = plugin_registry.install_plugin(
    "/path/to/plugin",
    source="claude_code"
)
```

### Ativar um Plugin para Tenant

```python
success, message = plugin_registry.activate_plugin(
    "plugin-name",
    tenant_id=1,
    department_id=None  # Opcional
)
```

### Obter Skills de Plugins Ativos

```python
skills = plugin_registry.get_plugin_skills(
    tenant_id=1,
    department_id=None
)
```

## Formato do Plugin Claude Code

O plugin deve seguir o formato padrão do Claude Code:

```
my-plugin/
├── manifest.json (ou .claude-plugin/plugin.json)
├── skills/
│   └── my-skill/
│       └── SKILL.md
├── hooks/
│   └── hooks.json
└── .mcp.json
```

### manifest.json

```json
{
  "name": "my-plugin",
  "displayName": "My Plugin",
  "version": "1.0.0",
  "description": "Description of my plugin",
  "author": {
    "name": "Author Name"
  },
  "license": "MIT"
}
```

## URLs

- `/plugins/` - Lista de plugins
- `/plugins/<uuid>/` - Detalhes do plugin
- `/plugins/install/` - Instalar plugin
- `/plugins/<uuid>/activate/` - Ativar plugin
- `/plugins/<uuid>/deactivate/` - Desativar plugin
- `/plugins/<uuid>/uninstall/` - Desinstalar plugin
- `/plugins/audit/` - Logs de auditoria
- `/plugins/api/skills/` - API de skills ativas

## Testes

```bash
# Rodar todos os testes
python -m pytest plugin/tests/ -v

# Rodar testes específicos
python -m pytest plugin/tests/test_models.py -v
python -m pytest plugin/tests/test_adapter.py -v
```

## Conformidade

- **LGPD/PL 2338**: Todas as ações de plugins são registradas em `PluginAuditLog`
- **Multi-tenancy**: Plugins são ativados por tenant com herança departamento/agente
- **Isolamento**: Plugins de terceiros não acessam dados de outros tenants

## Próximos Passos

- [ ] DeepSeek/Cordis adapter
- [ ] Marketplace de plugins
- [ ] Hot-reload
- [ ] Plugin scopes (user/project/local)
- [ ] Integração com harness_permissions