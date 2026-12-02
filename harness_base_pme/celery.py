# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração do Celery para o projeto Harness Base PME. | sha256:0c4cd368
"""Configuração do Celery para o projeto Harness Base PME."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness_base_pme.settings.dev")

app = Celery("harness_base_pme")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    """Tarefa de teste do Celery."""
    print(f"Request: {self.request!r}")
