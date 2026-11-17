# TRACE: 008-alta-coesao-baixo-acoplamento | Configuracao do app 'a2a'. | sha256:79b6bf92
"""Configuracao do app `a2a`.

Feature 003 - Motor de Agentes (Fase 4, T031).
"""

from django.apps import AppConfig


class A2aConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "a2a"
    verbose_name = "A2A Hub"
