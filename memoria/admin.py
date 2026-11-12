# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app memoria. | sha256:844b6ac0
"""Admin do app memoria."""

from django.contrib import admin

from .models import EpisodicMemory, RagQueryLog, SemanticDocument, SemanticDocumentChunk


@admin.register(EpisodicMemory)
class EpisodicMemoryAdmin(admin.ModelAdmin):
    """Administração de memórias episódicas."""

    list_display = ("employee", "key", "updated_at")


@admin.register(SemanticDocument)
class SemanticDocumentAdmin(admin.ModelAdmin):
    """Administração de documentos semânticos."""

    list_display = ("document_name", "department", "status")


@admin.register(SemanticDocumentChunk)
class SemanticDocumentChunkAdmin(admin.ModelAdmin):
    """Administração de chunks semânticos."""

    list_display = ("document", "department", "source_reference")


@admin.register(RagQueryLog)
class RagQueryLogAdmin(admin.ModelAdmin):
    """Administração de consultas RAG."""

    list_display = ("session", "results_count", "duration_ms", "created_at")
