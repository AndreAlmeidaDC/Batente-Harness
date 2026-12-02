# TRACE: 008-alta-coesao-baixo-acoplamento | Signals do MCP Hub — auto-instalacao de presets system_base. | sha256:8a2a1f2f
"""Signals do MCP Hub — auto-instalacao de presets system_base."""

import logging

from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(post_save, sender="multi_tenant.Tenant")
def instalar_presets_system_base(sender, instance, created, **kwargs):
    """Instala presets is_system_base para tenant recem-criado."""
    if not created:
        return

    from mcp_hub.models import McpPreset, McpServerConnector
    from multi_tenant.models import Department

    system_presets = McpPreset.objects.filter(is_active=True, is_system_base=True)
    if not system_presets.exists():
        return

    depto, _ = Department.objects.get_or_create(
        tenant=instance, name="Geral", defaults={"description": "Departamento geral do tenant"}
    )

    instalados = 0
    for preset in system_presets:
        exists = McpServerConnector.objects.filter(department=depto, preset_origin=preset).exists()
        if not exists:
            McpServerConnector.objects.create(
                tenant=instance,
                department=depto,
                name=preset.nome,
                transport_type=preset.transport_type,
                command=preset.command,
                args=preset.args,
                endpoint_url=preset.endpoint_url,
                preset_origin=preset,
                is_active=True,
                health_status="unknown",
            )
            instalados += 1
            logger.info(
                "Preset system_base '%s' instalado para tenant '%s'", preset.nome, instance.name
            )

    if instalados:
        logger.info(
            "Auto-install: %d presets system_base instalados para tenant '%s'",
            instalados,
            instance.name,
        )
