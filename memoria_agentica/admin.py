# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app memoria_agentica. | sha256:eb6f4807
"""Admin do app memoria_agentica."""

from django.contrib import admin

from .models import (
    ConfiguracaoMemoria,
    DreamingJob,
    MemoriaGovernancaEvento,
    MemoriaNota,
    SessaoMemoria,
)


@admin.register(ConfiguracaoMemoria)
class ConfiguracaoMemoriaAdmin(admin.ModelAdmin):
    """Admin de configuração de memória por escopo."""

    list_display = (
        "__str__",
        "working_habilitado",
        "episodic_habilitado",
        "semantic_habilitado",
        "procedural_habilitado",
        "min_confianca_injecao",
        "max_itens_injecao",
        "max_tokens_injecao",
        "dreaming_habilitado",
        "legado_leitura_habilitado",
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


@admin.action(description="Marcar notas selecionadas como verificadas")
def marcar_verificadas(modeladmin, request, queryset):
    """Marca notas como verificadas para curadoria humana."""
    queryset.update(verificado=True)


@admin.action(description="Expirar notas selecionadas")
def expirar_notas(modeladmin, request, queryset):
    """Marca notas como expiradas."""
    queryset.update(expirada=True)


@admin.action(description="Marcar notas selecionadas como quarentena")
def quarentenar_notas(modeladmin, request, queryset):
    """Coloca notas em quarentena operacional."""
    queryset.update(verificado=False, expirada=False, quarentenada=True)


@admin.action(description="Remover quarentena das notas selecionadas")
def desquarentenar_notas(modeladmin, request, queryset):
    """Remove quarentena operacional das notas selecionadas."""
    queryset.update(quarentenada=False)


@admin.register(MemoriaNota)
class MemoriaNotaAdmin(admin.ModelAdmin):
    """Admin de curadoria de notas de memória."""

    list_display = (
        "tipo",
        "conteudo_curto",
        "confianca",
        "verificado",
        "expirada",
        "quarentenada",
        "tenant",
        "fonte",
        "criado_em",
    )
    list_filter = ("tipo", "verificado", "expirada", "quarentenada", "fonte", "tenant")
    search_fields = ("conteudo", "tags", "tenant__name")
    actions = [marcar_verificadas, expirar_notas, quarentenar_notas, desquarentenar_notas]

    @admin.display(description="Conteúdo")
    def conteudo_curto(self, obj):
        return (obj.conteudo or "")[:80]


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


@admin.register(MemoriaGovernancaEvento)
class MemoriaGovernancaEventoAdmin(admin.ModelAdmin):
    """Admin de recibos de governança/DSAR da memória."""

    list_display = (
        "acao",
        "tenant",
        "escopo",
        "alvo_id",
        "django_removidos",
        "epochdb_removidos",
        "hard",
        "criado_em",
    )
    list_filter = ("acao", "escopo", "hard", "tenant")
    search_fields = ("alvo_id", "tenant__name", "acao")
