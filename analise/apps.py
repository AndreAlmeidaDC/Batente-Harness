# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app 'analise' (DuckDB embedded). | sha256:5323e598
"""Configuração do app `analise` (DuckDB embedded).

Feature 003 - Motor de Agentes (Fase 2, T020).
"""

from django.apps import AppConfig


class AnaliseConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "analise"
    verbose_name = "Analise de Dados (DuckDB)"
