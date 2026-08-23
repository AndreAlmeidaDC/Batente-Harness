# Data Delta: 005-mcp-hub-leigo

> Identificador: `005-mcp-hub-leigo`
> Data: `2026-08-22`

## Resumo

Novo model `McpActivationLog` para audit log de ativações. Campo `obtention_url` adicionado ao schema JSON de `config_fields` (sem migration).

## Novos models

### McpActivationLog

```python
class McpActivationLog(models.Model):
    """Registro de ativações de MCP para rastreabilidade."""

    METODOS = (
        ("wizard", "Wizard manual"),
        ("copilot", "Copilot LLM"),
    )

    id = models.BigAutoField(primary_key=True)
    employee = models.ForeignKey(
        Employee, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="mcp_activation_logs", verbose_name="Funcionário",
    )
    preset = models.ForeignKey(
        McpPreset, on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name="activation_logs", verbose_name="Preset",
    )
    connector_id = models.UUIDField("Connector ID", null=True, blank=True)
    metodo = models.CharField("Método", max_length=10, choices=METODOS)
    message_text = models.TextField(
        "Mensagem do usuário", blank=True,
        help_text="Mensagem natural digitada no copilot (vazio se wizard)",
    )
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Log de ativação MCP"
        verbose_name_plural = "Logs de ativação MCP"
        indexes = [
            models.Index(fields=["preset", "metodo"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.get_metodo_display()} {self.preset} em {self.created_at}"
```

## Campos adicionados a models existentes

### McpPreset.config_fields (schema expandido)

Campo JSON existente. Schema expandido com `obtention_url`:

```json
{
  "name": "api_key",
  "label": "Chave da API",
  "type": "password",
  "required": true,
  "help_text": "Acesse o Console do Gmail API para gerar sua chave.",
  "obtention_url": "https://console.cloud.google.com/apis/credentials",
  "obtention_label": "Como obter esta chave"
}
```

**Sem migration** — JSONField existente, mudança de schema lógico.

## Migrações necessárias

| Migration | App | Conteúdo |
|-----------|-----|----------|
| `0002_mcpactivationlog.py` | `mcp_hub` | Cria model McpActivationLog com índices |

## Campos não afetados

- `McpServerConnector` — sem alterações
- `McpPreset` — sem alterações no model (apenas schema de config_fields)
- Models de outros apps — sem alterações

## Dados seed afetados

- `seed_mcp_presets.py`: 26 presets ganham `config_fields` com help_text e obtention_url
- Presets sem API key (12) permanecem sem config_fields
