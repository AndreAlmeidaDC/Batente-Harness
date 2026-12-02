# TRACE: 008-alta-coesao-baixo-acoplamento | Tasks Celery de observabilidade e conformidade (LGPD + PL 2338). | sha256:e08125bc
"""Tasks Celery de observabilidade e conformidade (LGPD + PL 2338).

O ``compliance_run`` do management command continua disponível para uso
manual; esta task é a porta de entrada agendada pelo Celery beat (T174).
"""

import logging

from celery import shared_task
from django.db import transaction

logger = logging.getLogger(__name__)


@shared_task(max_retries=2, default_retry_delay=300)
def compliance_diario(dias: int | None = None, *, dry_run: bool = False) -> dict:
    """Anonimiza, classifica risco e aplica retenção por tenant.

    Cada tenant é processado em ``transaction.atomic`` e com ``try/except``
    próprio: um tenant com erro não impede a limpeza dos demais (T174). A
    retenção é estritamente tenant-scoped (T181).

    Args:
        dias: Prazo operacional de retenção; ``None`` usa a configuração.
        dry_run: quando ``True``, conta sem remover.

    Returns:
        Dicionário com o total por etapa (``anonimizados``, ``classificados``,
        ``removidos``), o detalhamento por tabela e os tenants com falha.
    """
    from django.conf import settings

    from multi_tenant.models import Tenant
    from observabilidade.compliance import anonimizar_logs, limpar_retidos
    from observabilidade.evals import classificar_risco_tenant

    dias_operacional = dias if dias is not None else settings.OBSERVABILIDADE_RETENCAO_TOTAL_DIAS

    total_anonimizados = 0
    total_classificados = 0
    removidos_por_tabela: dict[str, int] = {}
    falhas: list[str] = []

    for tenant in Tenant.objects.unscoped().all().iterator():
        tenant_id = str(tenant.id)
        try:
            total_anonimizados += anonimizar_logs(tenant_id, dias=dias_operacional)
            total_classificados += len(classificar_risco_tenant(tenant))
            with transaction.atomic():
                removidos = limpar_retidos(tenant_id, dias=dias_operacional, dry_run=dry_run)
            for tabela, quantidade in removidos.items():
                removidos_por_tabela[tabela] = removidos_por_tabela.get(tabela, 0) + quantidade
        except Exception:
            logger.exception(
                "compliance_diario falhou no tenant %s (%s)", tenant.name, tenant_id[:8]
            )
            falhas.append(tenant_id)

    total_removidos = sum(removidos_por_tabela.values())
    resultado = {
        "anonimizados": total_anonimizados,
        "classificados": total_classificados,
        "removidos": total_removidos,
        "removidos_por_tabela": removidos_por_tabela,
        "tenants_com_falha": falhas,
    }
    logger.info(
        "compliance_diario anonimizados=%d classificados=%d removidos=%d falhas=%d",
        total_anonimizados,
        total_classificados,
        total_removidos,
        len(falhas),
    )
    return resultado
