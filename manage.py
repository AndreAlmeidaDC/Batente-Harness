# TRACE: 008-alta-coesao-baixo-acoplamento | Ponto de entrada da linha de comando do projeto Harness Base PME. | sha256:49690b12
#!/usr/bin/env python
"""Ponto de entrada da linha de comando do projeto Harness Base PME."""

import os
import sys


def main():
    """Executa as tarefas administrativas do Django."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "harness_base_pme.settings.dev")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Não foi possível importar o Django. Confirme se ele está instalado "
            "e se o ambiente virtual está ativo."
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
