# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app multi_tenant. | sha256:ba38238a
"""Configuração do app multi_tenant."""

from django.apps import AppConfig


class MultiTenantConfig(AppConfig):
    """App de multi-tenancy e governança."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "multi_tenant"
