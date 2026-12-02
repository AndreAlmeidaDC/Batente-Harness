# TRACE: 008-alta-coesao-baixo-acoplamento | Admin do app billing_byok. | sha256:0a066718
"""Admin do app billing_byok."""

from django.contrib import admin

from .models import BillingPlan, Invoice, TenantByokConfig, TenantModelConfig


@admin.register(BillingPlan)
class BillingPlanAdmin(admin.ModelAdmin):
    """Administração de planos."""

    list_display = (
        "name",
        "price_monthly",
        "max_departments",
        "max_agents_per_dept",
        "allow_custom_llm_provider",
        "allow_external_mcp",
    )


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    """Administração de faturas."""

    list_display = (
        "tenant",
        "billing_period_start",
        "billing_period_end",
        "total_amount",
        "is_paid",
    )


@admin.register(TenantByokConfig)
class TenantByokConfigAdmin(admin.ModelAdmin):
    """Administração da configuração BYOK."""

    list_display = ("tenant", "plan", "byok_enabled", "byok_provider", "current_monthly_spend")


@admin.register(TenantModelConfig)
class TenantModelConfigAdmin(admin.ModelAdmin):
    """Administração dos modelos LLM por tenant."""

    list_display = ("tenant", "provider", "model_name", "is_active")
    list_filter = ("provider", "is_active")
