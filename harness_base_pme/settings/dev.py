"""Configuração do ambiente de desenvolvimento."""

from .base import *  # noqa: F401,F403

DEBUG = True

# Sem Redis/Celery worker em desenvolvimento: tarefas rodam síncronas
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
}