"""Configuração do ambiente de desenvolvimento."""

from .base import *  # noqa: F401,F403

DEBUG = True

# Sem Redis/Celery worker em desenvolvimento: tarefas rodam síncronas
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"()": "harness_base_pme.settings.base.JSONFormatter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}