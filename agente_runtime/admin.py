# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app agente_runtime. | sha256:6b168540
"""Admin do app agente_runtime."""

from django.contrib import admin

from .models import AgentSession, AgentTemplate, AgentTraceEvent, CustoRecurso, SessionStep


@admin.register(AgentTemplate)
class AgentTemplateAdmin(admin.ModelAdmin):
    """Administração de templates de agente."""

    list_display = ("name", "department", "life_status", "is_active", "model_config")
    list_filter = ("life_status", "is_active")


@admin.register(AgentSession)
class AgentSessionAdmin(admin.ModelAdmin):
    """Administração de sessões."""

    list_display = ("agent_template", "employee", "status", "current_turn", "accumulated_cost")
    list_filter = ("status",)


@admin.register(SessionStep)
class SessionStepAdmin(admin.ModelAdmin):
    """Administração de passos de sessão."""

    list_display = ("session", "turn", "action", "tool", "status")


@admin.register(AgentTraceEvent)
class AgentTraceEventAdmin(admin.ModelAdmin):
    """Administração de eventos de rastreio do grafo."""

    list_display = ("session", "turn", "tipo", "no", "custo", "duracao_ms", "created_at")
    list_filter = ("tipo", "no")


@admin.register(CustoRecurso)
class CustoRecursoAdmin(admin.ModelAdmin):
    """Administração da medição de custo de recursos."""

    list_display = ("tenant", "momento", "recurso", "provedor", "modelo", "custo", "created_at")
    list_filter = ("momento", "recurso")
