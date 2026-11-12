# TRACE: 008-alta-coesao-baixo-acoplamento | Models do A2A Hub — Agent Cards, Connectors e Delegation Log. | sha256:edfa4848
"""Models do A2A Hub — Agent Cards, Connectors e Delegation Log."""

import uuid

from django.db import models


class A2aAgentCard(models.Model):
    """Cartao de identidade de um agente A2A (Agent Card)."""

    CARD_TYPES = [
        ("externa", "Externa"),
        ("local", "Local"),
    ]

    AUTH_CHOICES = [
        ("none", "Nenhuma"),
        ("api_key", "API Key"),
        ("bearer", "Bearer Token"),
    ]

    HEALTH_STATUS = [
        ("unknown", "Desconhecido"),
        ("healthy", "Saudavel"),
        ("error", "Erro"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.PROTECT,
        related_name="a2a_cards",
    )
    department = models.ForeignKey(
        "multi_tenant.Department",
        on_delete=models.PROTECT,
        related_name="a2a_cards",
    )
    nome = models.CharField("Nome", max_length=200)
    descricao = models.CharField("Descricao", max_length=500, blank=True)
    card_url = models.URLField(
        "URL do Agent Card",
        blank=True,
        help_text="URL externa (/.well-known/agent-card.json)",
    )
    card_type = models.CharField("Tipo", max_length=10, choices=CARD_TYPES, default="local")
    skills_json = models.JSONField(
        "Skills",
        default=list,
        blank=True,
        help_text='[{"id": "skill-id", "name": "Nome", "description": "...", "tags": ["tag"]}]',
    )
    endpoint_url = models.URLField("URL do Endpoint A2A", blank=True)
    auth_type = models.CharField(
        "Tipo de Auth", max_length=20, choices=AUTH_CHOICES, default="none"
    )
    auth_config = models.JSONField(
        "Config de Auth",
        default=dict,
        blank=True,
        help_text='{"header": "X-API-Key", "prefix": ""}',
    )
    capabilities = models.JSONField(
        "Capabilities",
        default=dict,
        blank=True,
        help_text='{"streaming": false, "push_notifications": false}',
    )
    provider_org = models.CharField("Organizacao", max_length=200, blank=True)
    provider_url = models.URLField("URL da Organizacao", blank=True)
    version = models.CharField("Versao", max_length=20, default="1.0")
    health_status = models.CharField(
        "Status", max_length=10, choices=HEALTH_STATUS, default="unknown"
    )
    last_health_check = models.DateTimeField("Ultimo Health Check", null=True, blank=True)
    # ── Circuit breaker e retry ─────────────────────────────────────────
    consecutive_failures = models.PositiveIntegerField(
        "Falhas consecutivas",
        default=0,
    )
    circuit_breaker_aberto_em = models.DateTimeField(
        "Circuit breaker aberto em",
        null=True,
        blank=True,
        help_text="Quando preenchido, chamadas são bloqueadas até este horário.",
    )
    timeout_s = models.PositiveIntegerField(
        "Timeout (s)",
        default=30,
        help_text="Timeout em segundos para chamadas A2A a este agente.",
    )
    max_retries = models.PositiveIntegerField(
        "Máximo de tentativas",
        default=2,
        help_text="Número de tentativas de retry em caso de falha transitória.",
    )
    is_active = models.BooleanField("Ativo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Agent Card A2A"
        verbose_name_plural = "Agent Cards A2A"
        ordering = ["department", "nome"]

    def __str__(self):
        return f"{self.nome} ({self.get_card_type_display()})"


class A2aConnector(models.Model):
    """Conexao ativa entre o tenant e um agente A2A."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        "multi_tenant.Tenant",
        on_delete=models.PROTECT,
        related_name="a2a_connectors",
    )
    department = models.ForeignKey(
        "multi_tenant.Department",
        on_delete=models.PROTECT,
        related_name="a2a_connectors",
    )
    name = models.CharField("Nome", max_length=200)
    agent_card = models.ForeignKey(
        A2aAgentCard,
        on_delete=models.PROTECT,
        related_name="conexoes",
    )
    api_key_vault_ref = models.CharField("Referencia Vault (API Key)", max_length=255, blank=True)
    is_active = models.BooleanField("Ativo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Conexao A2A"
        verbose_name_plural = "Conexoes A2A"
        unique_together = ["department", "agent_card"]

    def __str__(self):
        return f"{self.name} → {self.agent_card.nome}"


class A2aDelegationLog(models.Model):
    """Log de todas as operacoes A2A (delegacoes entre agentes)."""

    OPERACOES = [
        ("SendMessage", "Enviar mensagem"),
        ("GetTask", "Consultar tarefa"),
        ("CancelTask", "Cancelar tarefa"),
    ]

    STATUS_CHOICES = [
        ("ok", "Sucesso"),
        ("failed", "Falha"),
        ("timeout", "Timeout"),
    ]

    id = models.BigAutoField(primary_key=True)
    employee = models.ForeignKey(
        "multi_tenant.Employee",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="a2a_delegation_logs",
    )
    connector = models.ForeignKey(
        A2aConnector,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delegation_logs",
    )
    agent_card = models.ForeignKey(
        A2aAgentCard,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="delegation_logs",
    )
    operacao = models.CharField("Operacao", max_length=20, choices=OPERACOES, default="SendMessage")
    message_text = models.TextField("Mensagem", blank=True)
    result_summary = models.CharField("Resumo do Resultado", max_length=500, blank=True)
    status = models.CharField("Status", max_length=20, choices=STATUS_CHOICES, default="ok")
    duration_ms = models.PositiveIntegerField("Duracao (ms)", default=0)
    task_id_a2a = models.CharField("Task ID A2A", max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Log de Delegacao A2A"
        verbose_name_plural = "Logs de Delegacao A2A"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["operacao", "status"]),
            models.Index(fields=["created_at"]),
        ]

    def __str__(self):
        return f"{self.get_operacao_display()} → {self.get_status_display()} ({self.duration_ms}ms)"
