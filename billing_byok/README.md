# billing_byok

> Planos, faturas, BYOK (Bring Your Own Key), 17 provedores LLM, roteador e Vault de chaves.

**Conecta com:** multi_tenant (Tenant), agente_runtime (model_config), interface_no_code (billing hub)

**Segurança e governança:**
- VAULT_MODE=mock é bloqueado em produção (exige HashiCorp KV v2)
- Chaves de API nunca são logadas, nunca vão ao contexto do agente
- Adaptador HashiCorp para produção; modo mock apenas em desenvolvimento
- Chave Fernet nunca é gravada ao lado do token em modo mock de produção

---

## Primeiro usuário / super admin

O super admin é o primeiro usuário com acesso total ao ambiente e gerencia planos, faturas, BYOK e o Vault de chaves.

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

> **Versão 1 — Divulgação (tudo completo):** em produção (`DEBUG=False`) use `DJANGO_SECRET_KEY` real, PostgreSQL, `ALLOWED_HOSTS` sem curingas e `VAULT_MODE=hashicorp` (o modo `mock` é recusado fora de `DEBUG`). O super admin acessa `/admin/` e `/super-admin/`.

## Visao Geral

```
┌──────────────────────────────────────────────────────┐
│                    Tenant                             │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │
│  │ BillingPlan  │  │ TenantByok   │  │ TenantModel│ │
│  │ (assinatura) │  │ Config       │  │ Config     │ │
│  │              │  │ (BYOK+Budget)│  │ (17 prov.) │ │
│  └──────────────┘  └──────────────┘  └────────────┘ │
└──────────────────────────────────────────────────────┘
                        │
                        ▼
              ┌─────────────────┐
              │   RoteadorLLM   │
              │  resolve prov.  │
              │  injeta chave   │
              └────────┬────────┘
                       │
        ┌──────────────┼──────────────┐
        ▼              ▼              ▼
   ┌─────────┐   ┌──────────┐   ┌─────────┐
   │ OpenAI  │   │Anthropic │   │ Google  │
   │ ...     │   │ ...      │   │ ...     │
   └─────────┘   └──────────┘   └─────────┘
```

---

## Modelos

### BillingPlan

Plano de assinatura com limites e permissoes.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `name` | CharField | Nome do plano |
| `price_monthly` | Decimal | Preco mensal |
| `max_departments` | PositiveInt | Maximo de departamentos |
| `max_agents_per_dept` | PositiveInt | Maximo de agentes por departamento |
| `max_monthly_tokens` | PositiveBigInt | Maximo de tokens mensais |
| `allow_custom_llm_provider` | BooleanField | Permite LLM proprio (BYOK) |
| `allow_external_mcp` | BooleanField | Permite MCP externo |

### Invoice

Fatura gerada por periodo de uso.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `billing_period_start` | DateField | Inicio do periodo |
| `billing_period_end` | DateField | Fim do periodo |
| `base_amount` | Decimal | Valor base |
| `usage_amount` | Decimal | Valor de uso |
| `total_amount` | Decimal | Valor total |
| `is_paid` | BooleanField | Paga |

### TenantByokConfig

Configuracao BYOK e FinOps de um tenant.

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | OneToOne -> Tenant | Tenant |
| `plan` | FK -> BillingPlan | Plano ativo |
| `byok_enabled` | BooleanField | BYOK habilitado |
| `byok_provider` | CharField | Provedor BYOK |
| `byok_model_name` | CharField | Modelo BYOK |
| `byok_api_key_vault_ref` | CharField | Referencia Vault da chave |
| `platform_api_key_vault_ref` | CharField | Chave da plataforma |
| `max_monthly_budget` | Decimal | Orcamento mensal maximo |
| `current_monthly_spend` | Decimal | Gasto mensal atual |

### TenantModelConfig

Modelo LLM configurado por tenant (varios por tenant, um por agente).

| Campo | Tipo | Descricao |
|-------|------|-----------|
| `tenant` | FK -> Tenant | Tenant |
| `provider` | Choice | 17 provedores (ver abaixo) |
| `model_name` | CharField | ID do modelo no provedor |
| `api_key_vault_ref` | CharField | Referencia Vault da chave |
| `api_base_url` | CharField | URL base da API |
| `is_active` | BooleanField | Ativo |

---

## Provedores LLM (17)

| Provedor | Chave | Modelo Padrao |
|----------|-------|---------------|
| OpenAI | `openai` | gpt-4o-mini |
| Anthropic | `anthropic` | claude-3-5-haiku-latest |
| DeepSeek | `deepseek` | deepseek-chat |
| Azure OpenAI | `azure` | (config-driven) |
| Ollama | `ollama` | llama3.1 |
| Groq | `groq` | llama-3.1-70b-versatile |
| NVIDIA NIM | `nvidia` | meta/llama-3.1-70b-instruct |
| Grok (xAI) | `grok` | grok-2 |
| OpenRouter | `openrouter` | meta-llama/llama-3.1-70b-instruct |
| Together AI | `together` | meta-llama/llama-3.1-70b-instruct |
| Fireworks AI | `fireworks` | accounts/fireworks/models/llama-v3p1-70b-instruct |
| Perplexity | `perplexity` | llama-3.1-sonar-small-128k-online |
| DeepInfra | `deepinfra` | meta-llama/Meta-Llama-3.1-70B-Instruct |
| Google Gemini | `google` | gemini-2.5-flash |
| Amazon Bedrock | `bedrock` | anthropic.claude-3-5-haiku-20241022-v1:0 |
| Alibaba (Qwen) | `alibaba` | qwen-plus |
| Maritaca AI | `maritaca` | sabia-4-thinking |

---

## RoteadorLLM

Servico central que decide para qual provedor encaminhar a chamada.

```python
from billing_byok.services.roteador import RoteadorLLM

roteador = RoteadorLLM()
provider, config = roteador.resolver_provedor(tenant_id)
resultado = roteador.chamar(tenant_id, messages, max_tokens=4096)
```

**Fluxo:**
1. Resolve provedor (BYOK do tenant ou plataforma)
2. Obtem chave via Vault
3. Monta headers/body corretos por provedor
4. Envia requisicao HTTP
5. Extrai resposta no formato padrao
6. Registra metricas de custo

---

## Vault

Armazena chaves de API de forma segura.

| Modo | Uso |
|------|-----|
| `mock` | Desenvolvimento (chaves em texto plano) |
| `hashicorp` | Producao (HashiCorp Vault) |

---

## Conexao com o Harness

| App | Dependencia |
|-----|------------|
| multi_tenant | Tenant -> TenantByokConfig |
| agente_runtime | AgentTemplate.model_config -> TenantModelConfig |
| interface_no_code | Billing hub, configuracao de provedores |
| ferramentas | McpServerConnector.api_key_vault_ref |

---

## Testes

```powershell
uv run python -m pytest billing_byok/tests/ -v
```
