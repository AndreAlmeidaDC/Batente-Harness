# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos do app de RAG híbrido (vetor + grafo) do Harness Base PME. | sha256:98368e91
"""Modelos do app de RAG (EpochDB) do Harness Base PME.

Este app é um componente independente de recuperação de conhecimento.
Não importa código de `memoria`; cada departamento possui escopo próprio
no índice EpochDB (vetor + triplas de grafo).
"""

import uuid

from django.conf import settings
from django.db import models

from multi_tenant.models import Department


def _obter_modelos_embedding() -> list[tuple[str, str]]:
    """Gera a lista de modelos: 1 local (mais preciso) + APIs de mercado."""
    local = [("intfloat/multilingual-e5-large", "E5 Multilingual Large (1024d, default)")]
    apis = [
        ("api_openai", "OpenAI (text-embedding-3-large)"),
        ("api_google", "Google Vertex AI (text-embedding-004)"),
        ("api_huggingface", "HuggingFace Inference API"),
        ("api_anthropic", "Anthropic (Voyage 3)"),
        ("api_cohere", "Cohere (embed-v4)"),
    ]
    return local + apis


EMBEDDING_MODEL_CHOICES = _obter_modelos_embedding()

EMBEDDING_PROVIDER_MAP = {
    "api_openai": "openai",
    "api_google": "google",
    "api_huggingface": "huggingface",
    "api_anthropic": "anthropic",
    "api_cohere": "cohere",
}

CHUNK_MODO_CHOICES = [
    ("caracteres", "Por caracteres (tamanho fixo)"),
    ("paragrafos", "Por paragrafos (respeita quebras de linha)"),
]

OVERLAP_TIPO_CHOICES = [
    ("quantidade", "Quantidade fixa (caracteres ou paragrafos)"),
    ("percentual", "Percentual do tamanho do chunk"),
]


class TenantRagConfig(models.Model):
    """Configuracao de RAG (embeddings + chunking) por tenant.

    Quando existe, tem prioridade sobre as configuracoes globais do Django
    settings. Quando nao existe, o sistema usa o default global. O grafo
    de conhecimento vive nas triplas do EpochDB (feature 009).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(
        "multi_tenant.Tenant",
        on_delete=models.CASCADE,
        related_name="rag_config",
        verbose_name="Tenant",
    )

    # -- Embeddings --
    modelo_embeddings = models.CharField(
        "Modelo de embeddings",
        max_length=200,
        choices=EMBEDDING_MODEL_CHOICES,
        default="intfloat/multilingual-e5-large",
        help_text="Modelo vetorial para indexacao e busca semantica.",
    )

    # -- Chave de API para modelos de mercado --
    embedding_api_key = models.CharField(
        "Chave de API (embeddings)",
        max_length=500,
        blank=True,
        default="",
        help_text="Chave de API necessaria quando o modelo e de provedor externo (OpenAI, Google, etc).",
    )
    embedding_vault_ref = models.CharField(
        "Referencia de Vault (embeddings)",
        max_length=255,
        blank=True,
        default="",
        help_text=(
            "Referencia no vault da chave de embeddings; quando preenchida tem "
            "prioridade sobre embedding_api_key. O segredo nunca sai do app/vault."
        ),
    )

    # -- Chunking --
    chunk_modo = models.CharField(
        "Modo de chunking",
        max_length=20,
        choices=CHUNK_MODO_CHOICES,
        default="caracteres",
        help_text="Por caracteres (tamanho fixo) ou por paragrafos.",
    )
    chunk_tamanho = models.PositiveIntegerField(
        "Tamanho do chunk",
        default=5000,
        help_text="Numero de caracteres (max 10000) ou paragrafos (max 50) por trecho.",
    )
    chunk_overlap_tipo = models.CharField(
        "Tipo de overlap",
        max_length=20,
        choices=OVERLAP_TIPO_CHOICES,
        default="percentual",
        help_text="Quantidade fixa ou percentual do tamanho do chunk.",
    )
    chunk_overlap = models.PositiveIntegerField(
        "Overlap",
        default=10,
        help_text="Se tipo=quantidade: caracteres ou paragrafos. Se tipo=percentual: valor de 1 a 99.",
    )

    # -- Similaridade --
    similaridade_minima = models.DecimalField(
        "Similaridade minima",
        max_digits=4,
        decimal_places=3,
        default=0.500,
        help_text="Score minimo de similaridade (0.0 a 1.0) para incluir um chunk nos resultados.",
    )
    top_k_padrao = models.PositiveIntegerField(
        "Top K padrao",
        default=20,
        help_text="Numero maximo de chunks recuperados por consulta.",
    )

    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    updated_at = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        verbose_name = "Configuracao RAG"
        verbose_name_plural = "Configuracoes RAG"

    def clean(self):
        """Valida que o modelo escolhido casa com a dimensao do indice (T142).

        Raises:
            ValidationError: modelo desconhecido ou com dimensao
                incompativel com ``rag.config.DIMENSAO_VETORIAL``.
        """
        from django.core.exceptions import ValidationError

        from rag.embeddings import erro_dimensao_modelo

        erro = erro_dimensao_modelo(self.modelo_embeddings)
        if erro:
            raise ValidationError({"modelo_embeddings": erro})

    def __str__(self):
        return f"RAG {self.tenant.name}: {self.modelo_embeddings}"


class PoliticaProcessamentoExterno(models.Model):
    """Politica corporativa de envio de conteudo a provedores externos (RN-02/RF-11).

    Fonte autoritativa da politica (lacuna L-04): registro proprio do app
    ``rag``, sem FK de tenant — configuracao de tenant/agente nunca a
    sobrepoe. Ausencia de registro, ``habilitado=False`` ou provedor fora
    da lista autorizada nega o envio (fail-closed).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    habilitado = models.BooleanField(
        "Processamento externo autorizado",
        default=False,
        help_text="Autoriza envio de conteudo a provedores externos (ex.: Gemini).",
    )
    provedores_autorizados = models.CharField(
        "Provedores autorizados",
        max_length=200,
        blank=True,
        default="",
        help_text=(
            "Slugs externos autorizados, separados por virgula (ex.: gemini). Vazio = nenhum."
        ),
    )
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)
    atualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="Atualizado por",
    )

    class Meta:
        verbose_name = "Politica de processamento externo"
        verbose_name_plural = "Politicas de processamento externo"

    @property
    def provedores_lista(self) -> list[str]:
        """Slugs autorizados, normalizados e sem vazios."""
        return [
            parte.strip().lower()
            for parte in self.provedores_autorizados.split(",")
            if parte.strip()
        ]

    def __str__(self):
        estado = "autorizado" if self.habilitado else "negado"
        return f"Processamento externo {estado}: {self.provedores_autorizados or 'nenhum'}"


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
    titulo = models.CharField("Titulo", max_length=500, blank=True, default="")
    autor = models.CharField("Autor", max_length=255, blank=True, default="")
    fonte = models.CharField(
        "Fonte",
        max_length=255,
        blank=True,
        default="",
        help_text="Ex: URL, caminho original, sistema de origem.",
    )
    idioma = models.CharField(
        "Idioma",
        max_length=10,
        blank=True,
        default="",
        help_text="Codigo ISO 639-1 (ex: pt, en, es).",
    )
    total_paginas = models.PositiveIntegerField("Total de paginas", null=True, blank=True)
    data_criacao_doc = models.CharField(
        "Data de criacao do documento",
        max_length=30,
        blank=True,
        default="",
        help_text="Data original do documento (ex: 2024-01-15).",
    )
    tags = models.CharField(
        "Tags",
        max_length=500,
        blank=True,
        default="",
        help_text="Tags separadas por virgula para classificacao.",
    )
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
    escopo = models.CharField(
        "Escopo", max_length=20, choices=RagDocumento.ESCOPOS, default="departamento"
    )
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
    chunk_index = models.PositiveIntegerField("Indice do chunk")
    content = models.TextField("Conteudo")
    chroma_id = models.CharField("ID do chunk", max_length=64, unique=True)
    source_reference = models.CharField("Referencia de origem", max_length=255, blank=True)
    pagina = models.PositiveIntegerField(
        "Pagina", null=True, blank=True, help_text="Numero da pagina de origem (se aplicavel)."
    )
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
        Department,
        on_delete=models.PROTECT,
        related_name="rag_queries",
        verbose_name="Departamento",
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
