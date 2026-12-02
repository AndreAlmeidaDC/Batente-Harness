# TRACE: 008-alta-coesao-baixo-acoplamento | Tasks Celery de billing/BYOK — espelho de gasto mensal (T147). | sha256:8e90a1a0
"""Tasks Celery de billing/BYOK — espelho de gasto mensal (T147)."""

from __future__ import annotations

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="billing_byok.tasks.sincronizar_gastos_mensais")
def sincronizar_gastos_mensais() -> int:
    """Recalcula ``current_monthly_spend`` de todos os tenants (T147).

    O rollover do mês zera a janela calculada; sem chamadas no mês novo a
    coluna espelho ficaria desaté data — esta task cobre esse caso.

    Returns:
        Quantidade de configs sincronizadas.
    """
    from billing_byok.models import TenantByokConfig
    from billing_byok.services.orcamento import sincronizar_gasto_mensal

    total = 0
    for tenant_id in TenantByokConfig.objects.values_list("tenant_id", flat=True).distinct():
        sincronizar_gasto_mensal(tenant_id)
        total += 1
    if total:
        logger.info("Gasto mensal sincronizado para %d tenant(s)", total)
    return total
