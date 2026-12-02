# TRACE: 008-alta-coesao-baixo-acoplamento | Seed de presets MCP — delega para o comando canonico do mcp_hub. | sha256:2c7b2a38
"""Seed de presets MCP — delega para o comando canonico do mcp_hub.

Mantido apenas por compatibilidade de nome (``manage.py seed_mcp_presets``
resolve para este app por vir depois de ``mcp_hub`` em INSTALLED_APPS).
A lista de presets e a logica vivem em
``mcp_hub/management/commands/seed_mcp_presets.py``.
"""

from mcp_hub.management.commands.seed_mcp_presets import Command as _BaseCommand


class Command(_BaseCommand):
    """Herdado do mcp_hub — mesma lista de presets e mesmas opcoes."""

    pass
