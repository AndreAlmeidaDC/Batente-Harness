# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app billing_byok. | sha256:b496198a
"""Configuração do app billing_byok."""

from django.apps import AppConfig


class BillingByokConfig(AppConfig):
    """App de billing, FinOps e roteamento BYOK."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "billing_byok"
