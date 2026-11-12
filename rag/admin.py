# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app RAG: gestão de documentos e consultas. | sha256:eb7f12bd
"""Admin do app RAG: gestão de documentos e consultas."""

from django.contrib import admin

from rag.models import RagChunk, RagDocumento, RagQueryLog


@admin.register(RagDocumento)
class RagDocumentoAdmin(admin.ModelAdmin):
    """Documentos RAG com escopo por departamento."""

    list_display = ("document_name", "department", "status", "chunk_total", "created_at")
    list_filter = ("status", "department")
    search_fields = ("document_name",)
    readonly_fields = ("created_at",)


@admin.register(RagChunk)
class RagChunkAdmin(admin.ModelAdmin):
    """Chunks RAG."""

    list_display = ("document", "department", "chunk_index", "source_reference", "created_at")
    list_filter = ("department",)
    search_fields = ("content",)
    readonly_fields = ("created_at",)


@admin.register(RagQueryLog)
class RagQueryLogAdmin(admin.ModelAdmin):
    """Auditoria de consultas RAG."""

    list_display = ("query", "department", "modo", "results_count", "duration_ms", "created_at")
    list_filter = ("modo", "department", "created_at")
    search_fields = ("query",)
    readonly_fields = ("created_at",)
