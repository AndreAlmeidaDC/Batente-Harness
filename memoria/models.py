# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos de memória episódica e RAG do Harness Base PME. | sha256:68ce3c93
"""Modelos de memória episódica e RAG do Harness Base PME."""

import uuid

from django.db import models

from agente_runtime.models import AgentSession
from multi_tenant.models import Department, Employee


class EpisodicMemory(models.Model):
    """Memória de curto prazo do funcionário (perfil, preferências)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    employee = models.ForeignKey(
        Employee, on_delete=models.CASCADE, related_name="memories", verbose_name="Funcionário"
    )
    key = models.CharField("Chave", max_length=100)
    value = models.JSONField("Valor", default=dict)
    updated_at = models.DateTimeField("Atualizada em", auto_now=True)

    class Meta:
        verbose_name = "Memória episódica"
        verbose_name_plural = "Memórias episódicas"
        constraints = [
            models.UniqueConstraint(fields=["employee", "key"], name="unique_memory_per_employee")
        ]

    def __str__(self):
        return f"{self.employee.user_id} / {self.key}"


class SemanticDocument(models.Model):
    """Documento de conhecimento indexado para RAG."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="documents", verbose_name="Departamento"
    )
    document_name = models.CharField("Nome do documento", max_length=255)
    status = models.CharField("Status", max_length=30, default="indexado")

    class Meta:
        verbose_name = "Documento semântico"
        verbose_name_plural = "Documentos semânticos"

    def __str__(self):
        return f"{self.department.name} / {self.document_name}"


class SemanticDocumentChunk(models.Model):
    """Trecho (chunk) de documento com embedding para busca."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        SemanticDocument, on_delete=models.CASCADE, related_name="chunks", verbose_name="Documento"
    )
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="chunks", verbose_name="Departamento"
    )
    content = models.TextField("Conteúdo")
    vector_embedding = models.JSONField("Embedding", default=list, blank=True)
    source_reference = models.CharField("Referência de origem", max_length=255, blank=True)

    class Meta:
        verbose_name = "Trecho semântico"
        verbose_name_plural = "Trechos semânticos"
        indexes = [
            models.Index(fields=["department"]),
        ]

    def __str__(self):
        return f"{self.document.document_name} / chunk {self.pk}"


class RagQueryLog(models.Model):
    """Log de consultas de RAG para observabilidade."""

    id = models.BigAutoField(primary_key=True)
    session = models.ForeignKey(
        AgentSession, on_delete=models.CASCADE, related_name="rag_queries", verbose_name="Sessão"
    )
    query = models.TextField("Consulta")
    results_count = models.PositiveIntegerField("Resultados", default=0)
    duration_ms = models.PositiveIntegerField("Duração (ms)", default=0)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Consulta RAG"
        verbose_name_plural = "Consultas RAG"

    def __str__(self):
        return f"{self.session_id} / {self.query[:60]}"
