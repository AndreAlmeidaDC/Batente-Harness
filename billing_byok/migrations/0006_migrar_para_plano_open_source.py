# TRACE: 008-alta-coesao-baixo-acoplamento | Migração: plano único open-source ilimitado para todos os tenants. | sha256:pendente
"""Migra todos os tenants existentes para o plano open-source (ilimitado).

Após esta migração:
- O plano padrão de novos tenants passa a ser "open-source".
- Todos os TenantByokConfig existentes passam a ter plano = open-source
  e max_monthly_budget = None (sem limite de orçamento).
- Todos os tenants passam a ter active_plan_status = ACTIVE.
"""

from __future__ import annotations

from django.db import migrations


def migrar_tenants_para_open_source(apps, schema_editor):
    BillingPlan = apps.get_model("billing_byok", "BillingPlan")
    TenantByokConfig = apps.get_model("billing_byok", "TenantByokConfig")
    Tenant = apps.get_model("multi_tenant", "Tenant")

    # Garante que o plano open-source exista (idempotente).
    plano_open_source, _criado = BillingPlan.objects.get_or_create(
        name="open-source",
        defaults={
            "price_monthly": 0.00,
            "max_departments": 99,
            "max_agents_per_dept": 999,
            "max_monthly_tokens": 999_999_999_999,
            "allow_custom_llm_provider": True,
            "allow_external_mcp": True,
        },
    )

    # Ativa todos os tenants (remove PENDING/PAST_DUE/SUSPENDED/CANCELED).
    Tenant.objects.exclude(active_plan_status="ACTIVE").update(active_plan_status="ACTIVE")

    # Ajusta todas as configurações BYOK existentes.
    for config in TenantByokConfig.objects.all():
        config.plan = plano_open_source
        config.max_monthly_budget = None
        config.save(update_fields=["plan", "max_monthly_budget"])


def reverso(apps, schema_editor):
    """Não há reversão segura: o plano único é o padrão definitivo."""
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("billing_byok", "0005_add_model_pricing"),
        ("multi_tenant", "__latest__"),
    ]

    operations = [
        migrations.RunPython(migrar_tenants_para_open_source, reverso),
    ]
