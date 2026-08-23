"""Modelos do app de RAG híbrido (vetor + grafo) do Harness Base PME.

Este app é um componente independente de recuperação de conhecimento.
Não importa código de `memoria`; cada departamento possui escopo próprio
nos índices vetorial (ChromaDB) e de grafo (Neo4j).
"""

import uuid

from django.db import models

from multi_tenant.models import Department


class RagDocumento(models.Model):
    """Arquivo-fonte submetido para indexação híbrida."""

    STATUS = (
        ("PENDING", "Pendente"),
        ("INDEXED", "Indexado"),
        ("FAILED", "Falhou"),
    )

    ESCOPOS = (
        ("empresa", "Empresa"),
        ("departamento", "Departamento"),
        ("agente", "Agente"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    escopo = models.CharField("Escopo", max_length=20, choices=ESCOPOS, default="departamento")
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rag_documentos",
        verbose_name="Tenant (escopo empresa)",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rag_documentos",
        verbose_name="Departamento",
    )
    agent_template = models.ForeignKey(
        "agente_runtime.AgentTemplate",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rag_documentos",
        verbose_name="Agente",
    )
    document_name = models.CharField("Nome do documento", max_length=255)
    status = models.CharField("Status", max_length=20, choices=STATUS, default="PENDING")
    mime_type = models.CharField("Tipo MIME", max_length=50, blank=True)
    chunk_total = models.PositiveIntegerField("Total de chunks", default=0)
    erro = models.TextField("Erro", blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = models.Manager()

    class Meta:
        verbose_name = "Documento RAG"
        verbose_name_plural = "Documentos RAG"
        indexes = [
            models.Index(fields=["department"]),
        ]

    def __str__(self):
        if self.department:
            return f"{self.department.name} / {self.document_name}"
        return f"[{self.get_escopo_display()}] {self.document_name}"


class RagChunk(models.Model):
    """Trecho de documento com referência ao índice vetorial."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(
        RagDocumento, on_delete=models.CASCADE, related_name="rag_chunks", verbose_name="Documento"
    )
    escopo = models.CharField("Escopo", max_length=20, choices=RagDocumento.ESCOPOS, default="departamento")
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rag_chunks",
        verbose_name="Tenant (escopo empresa)",
    )
    department = models.ForeignKey(
        Department,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rag_chunks",
        verbose_name="Departamento",
    )
    agent_template = models.ForeignKey(
        "agente_runtime.AgentTemplate",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="rag_chunks",
        verbose_name="Agente",
    )
    chunk_index = models.PositiveIntegerField("Índice do chunk")
    content = models.TextField("Conteúdo")
    chroma_id = models.CharField("ID no ChromaDB", max_length=64, unique=True)
    source_reference = models.CharField("Referência de origem", max_length=255, blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = models.Manager()

    class Meta:
        verbose_name = "Chunk RAG"
        verbose_name_plural = "Chunks RAG"
        indexes = [
            models.Index(fields=["department"]),
            models.Index(fields=["chroma_id"]),
        ]

    def __str__(self):
        return f"{self.document.document_name} / chunk {self.chunk_index}"


class RagQueryLog(models.Model):
    """Auditoria de consultas de recuperação híbrida."""

    MODO = (
        ("hibrido", "Híbrido"),
        ("vetor", "Somente vetor"),
        ("grafo", "Somente grafo"),
    )

    id = models.BigAutoField(primary_key=True)
    department = models.ForeignKey(
        Department, on_delete=models.PROTECT, related_name="rag_queries", verbose_name="Departamento"
    )
    query = models.TextField("Consulta")
    modo = models.CharField("Modo", max_length=20, choices=MODO, default="hibrido")
    results_count = models.PositiveIntegerField("Resultados", default=0)
    duration_ms = models.PositiveIntegerField("Duração (ms)", default=0)
    origem = models.CharField("Origem", max_length=255, blank=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    objects = models.Manager()

    class Meta:
        verbose_name = "Consulta RAG"
        verbose_name_plural = "Consultas RAG"
        indexes = [
            models.Index(fields=["department"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.department.name} / {self.query[:60]}"