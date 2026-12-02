# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do app anonimizacao (Django AppConfig) | sha256:c58c7b53
from django.apps import AppConfig


class AnonimizacaoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "anonimizacao"
    verbose_name = "Anonimização de Dados (LGPD)"
