# TRACE: 008-alta-coesao-baixo-acoplamento | Modelos de billing, FinOps e BYOK do Harness Base PME. | sha256:fe5f29d1
"""Modelos de billing, FinOps e BYOK do Harness Base PME.

O Tenant recebe extensões BYOK (chaves, orçamento) e o sistema controla
planos e faturas. A leitura das chaves nunca ocorre neste app — quem
consome é o serviço de roteamento via adaptador de Vault.
"""

import uuid

from django.db import models

from multi_tenant.models import Tenant


class BillingPlan(models.Model):
    """Plano de assinatura com limites e permissões de recursos."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("Nome do plano", max_length=100)
    price_monthly = models.DecimalField("Preço mensal", max_digits=10, decimal_places=2)
    max_departments = models.PositiveIntegerField("Máximo de departamentos", default=1)
    max_agents_per_dept = models.PositiveIntegerField(
        "Máximo de agentes por departamento", default=1
    )
    max_monthly_tokens = models.PositiveBigIntegerField(
        "Máximo de tokens mensais", default=1_000_000
    )
    allow_custom_llm_provider = models.BooleanField("Permite LLM próprio (BYOK)", default=False)
    allow_external_mcp = models.BooleanField("Permite MCP externo", default=False)

    class Meta:
        verbose_name = "Plano de cobrança"
        verbose_name_plural = "Planos de cobrança"

    def __str__(self):
        return self.name


class Invoice(models.Model):
    """Fatura gerada por período de uso de um tenant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="invoices", verbose_name="Tenant"
    )
    billing_period_start = models.DateField("Início do período")
    billing_period_end = models.DateField("Fim do período")
    base_amount = models.DecimalField("Valor base", max_digits=10, decimal_places=2, default=0)
    usage_amount = models.DecimalField("Valor de uso", max_digits=10, decimal_places=2, default=0)
    total_amount = models.DecimalField("Valor total", max_digits=10, decimal_places=2, default=0)
    is_paid = models.BooleanField("Paga", default=False)
    paid_at = models.DateTimeField("Paga em", null=True, blank=True)

    class Meta:
        verbose_name = "Fatura"
        verbose_name_plural = "Faturas"

    def __str__(self):
        return f"{self.tenant.name} / {self.billing_period_start}"


class TenantByokConfig(models.Model):
    """Configuração BYOK e FinOps de um tenant.

    A chave da API é armazenada apenas como referência de Vault; o texto
    claro nunca é persistido neste modelo.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.OneToOneField(
        Tenant, on_delete=models.CASCADE, related_name="byok_config", verbose_name="Tenant"
    )
    plan = models.ForeignKey(
        BillingPlan, on_delete=models.PROTECT, related_name="tenants", verbose_name="Plano"
    )
    byok_enabled = models.BooleanField("BYOK habilitado", default=False)
    byok_provider = models.CharField("Provedor BYOK", max_length=50, blank=True)
    byok_model_name = models.CharField(
        "Modelo BYOK",
        max_length=100,
        blank=True,
        help_text="ID do modelo no provedor (ex: gpt-4o, claude-sonnet-4-20250514, gemini-2.5-flash). "
        "Deixe vazio para usar o modelo padrão do provedor.",
    )
    byok_api_key_vault_ref = models.CharField(
        "Referência Vault da chave BYOK", max_length=255, blank=True
    )
    byok_api_base_url = models.URLField("URL base da API BYOK", blank=True)
    platform_api_key_vault_ref = models.CharField(
        "Referência Vault da chave da plataforma", max_length=255, blank=True
    )
    max_monthly_budget = models.DecimalField(
        "Orçamento mensal máximo", max_digits=12, decimal_places=2, null=True, blank=True
    )
    current_monthly_spend = models.DecimalField(
        "Gasto mensal atual", max_digits=12, decimal_places=2, default=0
    )
    byok_api_key_cifrada = models.TextField(
        "Chave BYOK cifrada (banco)",
        blank=True,
        default="",
        help_text="Chave BYOK cifrada com Fernet + SECRET_KEY do Django. "
        "Usada quando não há Vault configurado (VAULT_MODE vazio).",
    )
    platform_api_key_cifrada = models.TextField(
        "Chave da plataforma cifrada (banco)",
        blank=True,
        default="",
        help_text="Chave da plataforma cifrada com Fernet + SECRET_KEY do Django. "
        "Usada quando não há Vault configurado (VAULT_MODE vazio).",
    )

    class Meta:
        verbose_name = "Configuração BYOK"
        verbose_name_plural = "Configurações BYOK"

    def __str__(self):
        return f"BYOK {self.tenant.name}"

    def can_start_session(self):
        """Indica se o tenant pode iniciar uma sessão (plano ativo + orçamento)."""
        if not self.tenant.is_active():
            return False
        if self.max_monthly_budget is not None:
            return self.current_monthly_spend < self.max_monthly_budget
        return True


class TenantModelConfig(models.Model):
    """Modelo LLM configurado por tenant (vários por tenant, um por agente).

    A chave da API é guardada apenas como referência de Vault; o texto
    claro nunca é persistido. Cada `AgentTemplate` aponta para um desses
    registros, permitindo que cada agente use um modelo diferente.
    """

    PROVIDER_CHOICES = [
        ("openai", "OpenAI"),
        ("anthropic", "Anthropic"),
        ("deepseek", "DeepSeek"),
        ("azure", "Azure OpenAI"),
        ("ollama", "Ollama"),
        ("groq", "Groq"),
        ("nvidia", "NVIDIA NIM"),
        ("grok", "Grok (xAI)"),
        ("openrouter", "OpenRouter"),
        ("together", "Together AI"),
        ("fireworks", "Fireworks AI"),
        ("perplexity", "Perplexity"),
        ("deepinfra", "DeepInfra"),
        ("google", "Google Gemini"),
        ("bedrock", "Amazon Bedrock"),
        ("alibaba", "Alibaba (Qwen/DashScope)"),
        ("maritaca", "Maritaca AI"),
        ("magalu", "Magalu Cloud AI Hub"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant, on_delete=models.PROTECT, related_name="model_configs", verbose_name="Tenant"
    )
    provider = models.CharField("Provedor", max_length=30, choices=PROVIDER_CHOICES)
    model_name = models.CharField(
        "Modelo",
        max_length=200,
        help_text="ID do modelo no provedor (ex: gpt-4o, claude-sonnet-4-20250514, gemini-2.5-flash, qwen-plus, sabia-4-thinking). "
        "Consulte a documentação do provedor para IDs válidos.",
    )
    api_key_vault_ref = models.CharField("Referência Vault da chave", max_length=255, blank=True)
    api_key_cifrada = models.TextField(
        "Chave de API cifrada (banco)",
        blank=True,
        default="",
        help_text="Chave de API cifrada com Fernet + SECRET_KEY do Django. "
        "Usada quando não há Vault configurado (VAULT_MODE vazio).",
    )
    api_base_url = models.CharField("URL base da API", max_length=255, blank=True)
    is_active = models.BooleanField("Ativo", default=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)

    class Meta:
        verbose_name = "Modelo configurado"
        verbose_name_plural = "Modelos configurados"
        indexes = [models.Index(fields=["tenant", "is_active"])]

    def __str__(self):
        return f"{self.tenant.name} / {self.provider} / {self.model_name}"


class ModelPricing(models.Model):
    """Tabela de preços por modelo/provedor de LLM.

    Permite cálculo preciso de custos baseado no modelo específico utilizado,
    em vez de usar preços hardcoded. Suporta cached tokens (desconto) para
    provedores que oferecem essa funcionalidade (OpenAI, Anthropic, Google).
    """

    PROVIDER_CHOICES = [
        ("openai", "OpenAI"),
        ("anthropic", "Anthropic"),
        ("deepseek", "DeepSeek"),
        ("azure", "Azure OpenAI"),
        ("ollama", "Ollama"),
        ("groq", "Groq"),
        ("nvidia", "NVIDIA NIM"),
        ("grok", "Grok (xAI)"),
        ("openrouter", "OpenRouter"),
        ("together", "Together AI"),
        ("fireworks", "Fireworks AI"),
        ("perplexity", "Perplexity"),
        ("deepinfra", "DeepInfra"),
        ("google", "Google Gemini"),
        ("bedrock", "Amazon Bedrock"),
        ("alibaba", "Alibaba (Qwen/DashScope)"),
        ("maritaca", "Maritaca AI"),
        ("magalu", "Magalu Cloud AI Hub"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField("Provedor", max_length=50, choices=PROVIDER_CHOICES)
    model_name = models.CharField("Modelo", max_length=200)
    input_price_per_m = models.DecimalField(
        "Preço input ($/1M tokens)",
        max_digits=10,
        decimal_places=6,
    )
    output_price_per_m = models.DecimalField(
        "Preço output ($/1M tokens)",
        max_digits=10,
        decimal_places=6,
    )
    cached_input_price_per_m = models.DecimalField(
        "Preço cached input ($/1M tokens)",
        max_digits=10,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Preço para tokens cacheados (ex: OpenAI, Anthropic). Deixe vazio se não suportado.",
    )
    cache_write_price_per_m = models.DecimalField(
        "Preço cache write ($/1M tokens)",
        max_digits=10,
        decimal_places=6,
        null=True,
        blank=True,
        help_text="Preço para escrita no cache (ex: Anthropic). Geralmente mais caro que input normal.",
    )
    is_active = models.BooleanField("Ativo", default=True)
    created_at = models.DateTimeField("Criado em", auto_now_add=True)
    updated_at = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        verbose_name = "Preço de modelo"
        verbose_name_plural = "Preços de modelos"
        unique_together = ["provider", "model_name"]
        indexes = [
            models.Index(fields=["provider", "model_name"]),
            models.Index(fields=["is_active"]),
        ]

    def __str__(self):
        return f"{self.provider}/{self.model_name}: ${self.input_price_per_m}/${self.output_price_per_m} per 1M"
