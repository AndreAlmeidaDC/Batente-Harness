# Data Delta: A2A Hub

> Identificador: `006-a2a-hub`
> Data: `2026-08-22`

## Models novos

### A2aAgentCard

| Campo | Tipo | Args | Notes |
|-------|------|------|-------|
| id | UUIDField | pk, default=uuid4, editable=False | Padrão |
| tenant | ForeignKey(Tenant) | on_delete=PROTECT, related_name="a2a_cards" | Escopo |
| department | ForeignKey(Department) | on_delete=PROTECT, related_name="a2a_cards" | Escopo |
| nome | CharField(200) | | Nome do agente |
| descricao | CharField(500) | blank=True | Descrição |
| card_url | URLField | blank=True | URL externa (/.well-known/agent-card.json) |
| card_type | CharField(10) | choices=[("externa","Externa"),("local","Local")] | Origem |
| skills_json | JSONField | default=list, blank=True | Skills do card [{id, name, description, tags}] |
| endpoint_url | URLField | blank=True | URL do endpoint A2A |
| auth_type | CharField(20) | choices=[("none","Nenhuma"),("api_key","API Key"),("bearer","Bearer Token")] | Auth |
| auth_config | JSONField | default=dict, blank=True | Config de auth (header, prefix) |
| capabilities | JSONField | default=dict, blank=True | {streaming: false, push_notifications: false} |
| provider_org | CharField(200) | blank=True | Organização |
| provider_url | URLField | blank=True | URL da organização |
| version | CharField(20) | default="1.0" | Versão do card |
| health_status | CharField(10) | choices=[("unknown","Desconhecido"),("healthy","Saudável"),("error","Erro")] | Status |
| last_health_check | DateTimeField | null=True, blank=True | Último check |
| is_active | BooleanField | default=True | Toggle |
| created_at | DateTimeField | auto_now_add=True | |

Meta: ordering = ["department", "nome"]

### A2aConnector

| Campo | Tipo | Args | Notes |
|-------|------|------|-------|
| id | UUIDField | pk, default=uuid4, editable=False | |
| tenant | ForeignKey(Tenant) | on_delete=PROTECT, related_name="a2a_connectors" | |
| department | ForeignKey(Department) | on_delete=PROTECT, related_name="a2a_connectors" | |
| name | CharField(200) | | Nome da conexão |
| agent_card | ForeignKey(A2aAgentCard) | on_delete=PROTECT, related_name="conexoes" | Card associado |
| api_key_vault_ref | CharField(255) | blank=True | Referência Vault |
| is_active | BooleanField | default=True | Toggle |
| created_at | DateTimeField | auto_now_add=True | |

Meta: unique_together = ["department", "agent_card"]

### A2aDelegationLog

| Campo | Tipo | Args | Notes |
|-------|------|------|-------|
| id | BigAutoField | pk | Padrão logs |
| employee | ForeignKey(Employee) | on_delete=SET_NULL, null=True | Quem delegou |
| connector | ForeignKey(A2aConnector) | on_delete=SET_NULL, null=True | Conexão usada |
| agent_card | ForeignKey(A2aAgentCard) | on_delete=SET_NULL, null=True | Card destino |
| operacao | CharField(20) | choices=[("SendMessage","Enviar"),("GetTask","Consultar"),("CancelTask","Cancelar")] | |
| message_text | TextField | blank=True | Mensagem enviada |
| result_summary | CharField(500) | blank=True | Resumo do resultado |
| status | CharField(20) | choices=[("ok","Sucesso"),("failed","Falha"),("timeout","Timeout")] | |
| duration_ms | PositiveIntegerField | default=0 | Latência |
| task_id_a2a | CharField(100) | blank=True | ID da task A2A remota |
| created_at | DateTimeField | auto_now_add=True | |

Meta: indexes = [Index(fields=["operacao","status"]), Index(fields=["created_at"])]

## Migrations

- `a2a_hub/migrations/0001_initial.py` — cria as 3 tabelas

## Arquivos afetados (fora de a2a_hub/)

- `harness_base_pme/settings/base.py` — INSTALLED_APPS += ["a2a_hub"]
- `harness_base_pme/urls.py` — path("a2a/", include("a2a_hub.urls"))
- `interface_no_code/templates/base.html` — sidebar link
