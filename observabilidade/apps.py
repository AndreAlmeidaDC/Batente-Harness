"""App de observabilidade LLM — instrumentacao, compliance e dashboard."""

from django.apps import AppConfig


class ObservabilidadeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "observabilidade"
    verbose_name = "Observabilidade LLM"
