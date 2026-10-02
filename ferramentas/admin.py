"""Admin do app ferramentas."""

from django.contrib import admin

from .models import McpServerConnector, ToolCallLog


@admin.register(McpServerConnector)
class McpServerConnectorAdmin(admin.ModelAdmin):
    """Administração de servidores MCP."""

    list_display = ("name", "department", "transport_type", "is_active")


@admin.register(ToolCallLog)
class ToolCallLogAdmin(admin.ModelAdmin):
    """Administração de chamadas de ferramenta."""

    list_display = ("session", "tool_name", "status", "duration_ms")
