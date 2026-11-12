# TRACE: 008-alta-coesao-baixo-acoplamento | Config do app A2A Hub. | sha256:5c670864
"""Config do app A2A Hub."""

from django.apps import AppConfig


class A2aHubConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "a2a_hub"
    verbose_name = "A2A Hub"
