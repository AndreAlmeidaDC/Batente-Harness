# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app plugin (Django AppConfig) | sha256:d4fe6887
from django.apps import AppConfig


class PluginConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "plugin"
