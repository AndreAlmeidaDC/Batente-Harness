# mcp_hub

> Marketplace MCP com 42 presets (incl. 3 verticais BR), instalacao, ativacao e auditoria.

**Conecta com:** ferramentas (McpServerConnector), agente_runtime (AgentTemplate)

---

## Visao Geral

```
┌─────────────────────────────────────────────────────┐
│                  MCP Hub                             │
│           (marketplace de presets MCP)               │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌──────────────────────────────────────────────┐   │
│  │             42 McpPresets                     │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐        │   │
│  │  │ Google  │ │Microsoft│ │ Slack   │ ...     │   │
│  │  │Workspace│ │  365    │ │         │         │   │
│  │  └─────────┘ └─────────┘ └─────────┘        │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐        │   │
│  │  │ Fiscal  │ │Juridico │ │  Agro   │  BR    │   │
│  │  │  BR     │ │  BR     │ │  BR     │        │   │
│  │  └─────────┘ └─────────┘ └─────────┘        │   │
│  └──────────────────────────────────────────────┘   │
│                       │                              │
│                       ▼                              │
│  ┌──────────────────────────────────────────────┐   │
│  │         McpServerConnector                    │   │
│  │    (instancia ativa por departamento)         │   │
│  └──────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────┘
```

---

## Modelos

### McpPreset

Template pre-configurado de servidor MCP.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `nome` | CharField | Nome do preset |
| `descricao` | TextField | Descricao |
| `categoria` | Choice | 15 categorias |
| `transport_type` | Choice | STDIO / SSE / STREAMABLE_HTTP |
| `command` | CharField | Comando |
| `args` | JSONField | Argumentos |
| `config_fields` | JSONField | Campos dinamicos para UI |
| `requires_api_key` | BooleanField | Requer chave de API |
| `api_key_env_var` | CharField | Variavel de ambiente |

### McpServerConnector

Conexao MCP ativa (versao estendida com health checks).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `health_status` | Choice | unknown / healthy / error |
| `last_health_check` | DateTimeField | Ultimo check |
| `api_key_vault_ref` | CharField | Referencia Vault |
| `preset_origin` | FK -> McpPreset | Preset de origem |
| `user_config` | JSONField | Configuracao do usuario |

### McpActivationLog

Log de ativacao de presets (rastreabilidade).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `employee` | FK -> Employee | Funcionario |
| `preset` | FK -> McpPreset | Preset ativado |
| `metodo` | Choice | wizard / copilot |
| `message_text` | TextField | Mensagem de ativacao |

---

## 15 Categorias de Presets

| Categoria | Exemplos |
|-----------|----------|
| **Produtividade** | Google Workspace, Microsoft 365 |
| **Comunicacao** | Slack, Discord, WhatsApp Business |
| **CRM** | Salesforce, HubSpot |
| **Financeiro** | Stripe, PayPal |
| **Search** | Brave Search, Tavily |
| **Infra** | GitHub, GitLab, Docker |
| **Fiscal BR** | NFSe, NFe, e-Social |
| **Juridico BR** | Consulta processual, DIAT |
| **Agro BR** | SAFRA, Rallys, commodities |

---

## Fluxo de Instalacao

```
1. Usuario browse MCP Hub
        │
        ▼
2. Seleciona preset
        │
        ▼
3. Configura API key (se necessario)
        │
        ▼
4. Ativa para departamento
        │
        ▼
5. McpServerConnector criado
        │
        ▼
6. Health check automatico
        │
        ▼
7. Disponivel para AgentTemplate
```

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| ferramentas | McpPreset -> McpServerConnector |
| agente_runtime | AgentTemplate.mcp_servers -> McpServerConnector |
| interface_no_code | MCP Hub UI, wizard |

---

## Testes

```powershell
uv run python -m pytest mcp_hub/tests/ -v
```
