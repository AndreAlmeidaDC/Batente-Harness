from django.apps import AppConfig


class McpHubConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "mcp_hub"
    verbose_name = "MCP Hub"
    default_rank = 60

    def ready(self):
        import mcp_hub.signals  # noqa: F401
