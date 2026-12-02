# TRACE: 008-alta-coesao-baixo-acoplamento | Métricas agente/modelo, custo por período | sha256:5342b26a
"""Metricas agregadas de observabilidade.

Fornece funcoes para calcular metricas de custo, latencia e qualidade
por tenant, agente, modelo e periodo.
"""

from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from django.db import models
from django.db.models import Avg, Count, Max, Min, Sum
from django.utils import timezone

logger = logging.getLogger(__name__)


def metricas_tenant(tenant_id: str, dias: int = 7) -> dict[str, Any]:
    """Metricas agregadas de um tenant.

    Args:
        tenant_id: ID do tenant
        dias: Periodo em dias

    Returns:
        Dict com metricas
    """
    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    inicio = timezone.now() - timedelta(days=dias)

    custos = CustoRecurso.objects.filter(
        tenant_id=tenant_id, recurso="llm", created_at__gte=inicio
    ).aggregate(
        total_custo=Sum("custo"),
        total_tokens=Sum("quantidade"),
        total_chamadas=Count("id"),
        custo_medio=Avg("custo"),
        custo_maximo=Max("custo"),
    )

    latencias = AgentTraceEvent.objects.filter(
        tipo="llm", duracao_ms__isnull=False, created_at__gte=inicio
    ).aggregate(
        latencia_media=Avg("duracao_ms"),
        latencia_minima=Min("duracao_ms"),
        latencia_maxima=Max("duracao_ms"),
    )

    cache = CustoRecurso.objects.filter(
        tenant_id=tenant_id, recurso="llm", created_at__gte=inicio
    ).aggregate(
        hits=Count("id", filter=models.Q(cache_hit=True)),
        total=Count("id"),
    )

    hit_rate = 0.0
    if cache["total"] and cache["total"] > 0:
        hit_rate = (cache["hits"] or 0) / cache["total"]

    return {
        "tenant_id": tenant_id,
        "periodo_dias": dias,
        "custos": custos,
        "latencias": latencias,
        "cache_hit_rate": round(hit_rate, 3),
    }


def metricas_agente(agent_template_id: str, dias: int = 7) -> dict[str, Any]:
    """Metricas agregadas de um agente.

    Args:
        agent_template_id: ID do agent template
        dias: Periodo em dias

    Returns:
        Dict com metricas
    """
    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    inicio = timezone.now() - timedelta(days=dias)

    custos = CustoRecurso.objects.filter(
        agent_template_id=agent_template_id,
        recurso="llm",
        created_at__gte=inicio,
    ).aggregate(
        total_custo=Sum("custo"),
        total_tokens=Sum("quantidade"),
        total_chamadas=Count("id"),
        custo_medio=Avg("custo"),
    )

    latencias = AgentTraceEvent.objects.filter(
        session__agent_template_id=agent_template_id,
        tipo="llm",
        duracao_ms__isnull=False,
        created_at__gte=inicio,
    ).aggregate(
        latencia_media=Avg("duracao_ms"),
        latencia_maxima=Max("duracao_ms"),
    )

    return {
        "agent_template_id": agent_template_id,
        "periodo_dias": dias,
        "custos": custos,
        "latencias": latencias,
    }


def metricas_modelo(tenant_id: str, dias: int = 7) -> list[dict[str, Any]]:
    """Metricas por modelo LLM.

    Args:
        tenant_id: ID do tenant
        dias: Periodo em dias

    Returns:
        Lista de metricas por modelo
    """
    from agente_runtime.models import CustoRecurso

    inicio = timezone.now() - timedelta(days=dias)

    por_modelo = (
        CustoRecurso.objects.filter(tenant_id=tenant_id, recurso="llm", created_at__gte=inicio)
        .values("provedor", "modelo")
        .annotate(
            total_custo=Sum("custo"),
            total_tokens=Sum("quantidade"),
            total_chamadas=Count("id"),
            custo_medio=Avg("custo"),
        )
        .order_by("-total_custo")
    )

    return list(por_modelo)


def custo_por_periodo(
    tenant_id: str, dias: int = 30, intervalo: str = "dia"
) -> list[dict[str, Any]]:
    """Custo agregado por periodo.

    Args:
        tenant_id: ID do tenant
        dias: Periodo total em dias
        intervalo: 'dia', 'semana' ou 'mes'

    Returns:
        Lista de custos por periodo
    """
    from django.db.models.functions import TruncDay, TruncMonth, TruncWeek

    from agente_runtime.models import CustoRecurso

    inicio = timezone.now() - timedelta(days=dias)

    trunc_fn = {
        "dia": TruncDay,
        "semana": TruncWeek,
        "mes": TruncMonth,
    }.get(intervalo, TruncDay)

    dados = (
        CustoRecurso.objects.filter(tenant_id=tenant_id, recurso="llm", created_at__gte=inicio)
        .annotate(periodo=trunc_fn("created_at"))
        .values("periodo")
        .annotate(total_custo=Sum("custo"), total_tokens=Sum("quantidade"))
        .order_by("periodo")
    )

    return list(dados)
