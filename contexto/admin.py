"""Admin do app contexto."""

from django.contrib import admin

from .models import CompactionEvent, ContextProfile


@admin.register(ContextProfile)
class ContextProfileAdmin(admin.ModelAdmin):
    """Administração de perfis de contexto."""

    list_display = ("agent_template", "provider", "stable_hash")


@admin.register(CompactionEvent)
class CompactionEventAdmin(admin.ModelAdmin):
    """Administração de eventos de compactação."""

    list_display = ("session", "level", "reason", "tokens_saved", "created_at")
