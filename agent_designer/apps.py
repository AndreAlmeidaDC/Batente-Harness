# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app agent_designer (Django AppConfig) | sha256:57318bdb
from django.apps import AppConfig


class AgentDesignerConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "agent_designer"
    verbose_name = "Designer de Agentes"
