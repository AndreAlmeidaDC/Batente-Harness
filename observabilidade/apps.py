# TRACE: 008-alta-coesao-baixo-acoplamento | App de observabilidade LLM — instrumentacao, compliance e dashboard. | sha256:b3d8cbc3
"""App de observabilidade LLM — instrumentacao, compliance e dashboard."""

import logging
import sys

from django.apps import AppConfig

logger = logging.getLogger(__name__)

# Comandos que nao devem abrir exporter de telemetria (T182).
_COMANDOS_SEM_TRACING = {"migrate", "makemigrations", "collectstatic", "shell", "test"}


class ObservabilidadeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "observabilidade"
    verbose_name = "Observabilidade LLM"

    def ready(self) -> None:
        """Liga a instrumentacao OpenTelemetry na subida do processo.

        Sem este bootstrap, `OTEL_HABILITADO=True` nao produzia nenhum span:
        `instrumentar()` era escrito mas nunca chamado (T182). E idempotente
        por conta propria.
        """
        if any(comando in sys.argv for comando in _COMANDOS_SEM_TRACING):
            return

        from observabilidade.instrumentador import instrumentar

        try:
            instrumentar()
        except Exception:  # pragma: no cover - observabilidade nunca derruba o boot
            logger.exception("Falha ao instrumentar OpenTelemetry; seguindo sem tracing.")
