# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração ASGI do projeto Harness Base PME. | sha256:3182d6f2
"""Configuração ASGI do projeto Harness Base PME."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness_base_pme.settings.prod")

application = get_asgi_application()
