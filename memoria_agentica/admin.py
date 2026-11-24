# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app memoria_agentica. | sha256:adb3b330
# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app memoria_agentica. | sha256:pendente
"""Admin do app memoria_agentica."""

from django.contrib import admin

from .models import ConfiguracaoMemoria, DreamingJob, MemoriaNota, SessaoMemoria


@admin.register(ConfiguracaoMemoria)
class ConfiguracaoMemoriaAdmin(admin.ModelAdmin):
    list_display = (
        "__str__",
        "working_habilitado",
        "episodic_habilitado",
        "semantic_habilitado",
        "procedural_habilitado",
        "dreaming_habilitado",
        "dreaming_frequencia",
        "dreaming_budget_tokens",
        "criado_em",
    )
    list_filter = (
        "working_habilitado",
        "episodic_habilitado",
        "semantic_habilitado",
        "procedural_habilitado",
        "dreaming_habilitado",
        "dreaming_frequencia",
    )
    search_fields = ("tenant__name", "department__name", "agente__name")


@admin.register(MemoriaNota)
class MemoriaNotaAdmin(admin.ModelAdmin):
    list_display = (
        "tipo",
        "conteudo",
        "confianca",
        "verificado",
        "expirada",
        "tenant",
        "fonte",
        "criado_em",
    )
    list_filter = ("tipo", "verificado", "expirada", "fonte", "tenant")
    search_fields = ("conteudo", "tags", "tenant__name")


@admin.register(DreamingJob)
class DreamingJobAdmin(admin.ModelAdmin):
    list_display = (
        "status",
        "tenant",
        "sessoes_analisadas",
        "notas_criadas",
        "notas_promovidas",
        "tokens_consumidos",
        "criado_em",
    )
    list_filter = ("status", "tenant", "criado_em")
    search_fields = ("tenant__name", "erro")


@admin.register(SessaoMemoria)
class SessaoMemoriaAdmin(admin.ModelAdmin):
    list_display = ("session", "acao", "nota", "procedimento_id", "timestamp")
    list_filter = ("acao", "timestamp")
    search_fields = ("session_id", "procedimento_id")
