# TRACE: 008-alta-coesao-baixo-acoplamento | Orçamento mensal do tenant: gasto real, sincronização e bloqueio (T147). | sha256:1de4e029
"""Orçamento mensal do tenant: gasto real, sincronização e bloqueio (T147).

Fonte da verdade do gasto: soma de ``CustoRecurso`` do mês corrente
(janela de data — o rollover do mês é automático). O campo
``TenantByokConfig.current_monthly_spend`` é apenas um espelho para
exibição/admin, sincronizado a cada escrita de custo e por task diária;
o gate sempre relê a soma real.
"""

from __future__ import annotations

import logging
from datetime import datetime
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

logger = logging.getLogger(__name__)

ARREDONDAMENTO = Decimal("0.01")


def inicio_do_mes(momento: datetime | None = None) -> datetime:
    """Retorna o primeiro dia do mês de ``momento`` (fuso local).

    Args:
        momento: data de referência (default: agora).

    Returns:
        ``datetime`` do dia 1 às 00:00.
    """
    referencia = momento or timezone.now()
    return referencia.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def gasto_mensal(tenant_id, *, inicio: datetime | None = None) -> Decimal:
    """Soma dos custos do tenant no mês corrente (fonte da verdade).

    Args:
        tenant_id: UUID do tenant.
        inicio: janela inicial (default: início do mês atual).

    Returns:
        Total gasto em USD no período.
    """
    from agente_runtime.models import CustoRecurso

    total = CustoRecurso.objects.filter(
        tenant_id=tenant_id, created_at__gte=inicio or inicio_do_mes()
    ).aggregate(total=Sum("custo"))["total"] or Decimal("0")
    return Decimal(str(total))


def dentro_do_orcamento(tenant_id) -> bool:
    """True se o tenant pode gastar mais neste mês.

    Regras:
      - Sem ``TenantByokConfig`` ou ``max_monthly_budget`` nulo → sem limite;
      - ``gasto <= limite`` → dentro (``0`` bloqueia qualquer gasto > 0).

    Args:
        tenant_id: UUID do tenant.

    Returns:
        ``True`` quando o gasto mensal não excede o limite.
    """
    from billing_byok.models import TenantByokConfig

    config = TenantByokConfig.objects.filter(tenant_id=tenant_id).first()
    if config is None or config.max_monthly_budget is None:
        return True
    limite = Decimal(str(config.max_monthly_budget))
    return gasto_mensal(tenant_id) <= limite


def sincronizar_gasto_mensal(tenant_id) -> Decimal:
    """Atualiza ``current_monthly_spend`` com a soma real do mês (T147).

    Best-effort: escreve só quando o valor muda (2 casas decimais, formato
    do campo).

    Args:
        tenant_id: UUID do tenant.

    Returns:
        O total síncrono (2 casas).
    """
    from billing_byok.models import TenantByokConfig

    total = gasto_mensal(tenant_id).quantize(ARREDONDAMENTO)
    TenantByokConfig.objects.filter(tenant_id=tenant_id).exclude(
        current_monthly_spend=total
    ).update(current_monthly_spend=total)
    return total
