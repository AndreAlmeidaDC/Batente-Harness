# TRACE: 008-alta-coesao-baixo-acoplamento | Pacote do projeto Harness Base PME. | sha256:f147da9d
"""Pacote do projeto Harness Base PME.

Garante que a instância do Celery seja carregada junto com o Django.
"""

from .celery import app as celery_app

__all__ = ("celery_app",)
