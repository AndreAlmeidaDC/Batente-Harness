"""Configuração WSGI do projeto Harness Base PME."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness_base_pme.settings.prod")

application = get_wsgi_application()
