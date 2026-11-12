# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do A2A Hub. | sha256:a48b0deb
"""Admin do A2A Hub."""

from django.contrib import admin

from a2a_hub.models import A2aAgentCard, A2aConnector, A2aDelegationLog


@admin.register(A2aAgentCard)
class A2aAgentCardAdmin(admin.ModelAdmin):
    list_display = ["nome", "card_type", "department", "health_status", "is_active"]
    list_filter = ["card_type", "health_status", "is_active"]
    search_fields = ["nome", "descricao"]


@admin.register(A2aConnector)
class A2aConnectorAdmin(admin.ModelAdmin):
    list_display = ["name", "agent_card", "department", "is_active"]
    list_filter = ["is_active"]


@admin.register(A2aDelegationLog)
class A2aDelegationLogAdmin(admin.ModelAdmin):
    list_display = [
        "operacao",
        "status",
        "agent_card",
        "employee",
        "duration_ms",
        "created_at",
    ]
    list_filter = ["operacao", "status"]
    readonly_fields = [
        "employee",
        "connector",
        "agent_card",
        "operacao",
        "message_text",
        "result_summary",
        "status",
        "duration_ms",
        "task_id_a2a",
        "created_at",
    ]
