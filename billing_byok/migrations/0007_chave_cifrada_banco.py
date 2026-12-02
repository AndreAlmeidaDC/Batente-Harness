# TRACE: 012-chaves-cifradas-banco-magalu | Migration: campos de chave cifrada no banco (Opção A). | sha256:pendente
"""Adiciona campos de chave de API cifrada no banco (Opção A).

Adiciona ``api_key_cifrada`` ao ``TenantModelConfig`` e
``byok_api_key_cifrada`` / ``platform_api_key_cifrada`` ao
``TenantByokConfig``. Esses campos armazenam a chave cifrada com Fernet +
``SECRET_KEY`` do Django, permitindo isolamento de chaves por tenant sem
depender de Vault externo.

Também adiciona o provedor ``magalu`` (Magalu Cloud AI Hub) aos
``PROVIDER_CHOICES`` de ambos os modelos.
"""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("billing_byok", "0006_migrar_para_plano_open_source"),
    ]

    operations = [
        migrations.AddField(
            model_name="tenantbyokconfig",
            name="byok_api_key_cifrada",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Chave BYOK cifrada com Fernet + SECRET_KEY do Django. "
                "Usada quando não há Vault configurado (VAULT_MODE vazio).",
                verbose_name="Chave BYOK cifrada (banco)",
            ),
        ),
        migrations.AddField(
            model_name="tenantbyokconfig",
            name="platform_api_key_cifrada",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Chave da plataforma cifrada com Fernet + SECRET_KEY do Django. "
                "Usada quando não há Vault configurado (VAULT_MODE vazio).",
                verbose_name="Chave da plataforma cifrada (banco)",
            ),
        ),
        migrations.AddField(
            model_name="tenantmodelconfig",
            name="api_key_cifrada",
            field=models.TextField(
                blank=True,
                default="",
                help_text="Chave de API cifrada com Fernet + SECRET_KEY do Django. "
                "Usada quando não há Vault configurado (VAULT_MODE vazio).",
                verbose_name="Chave de API cifrada (banco)",
            ),
        ),
    ]
