"""Dashboard de observabilidade — views para embed do Phoenix.

Fornece views Django que embebedam o dashboard do Arize Phoenix
e mostram metricas agregadas de observabilidade.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.http import HttpRequest, JsonResponse
from django.shortcuts import render

logger = logging.getLogger(__name__)


def dashboard_observabilidade(request: HttpRequest):
    """View principal do dashboard de observabilidade.

    Embebeda o Phoenix via iframe ou mostra metricas basicas
    quando Phoenix nao esta disponivel.
    """
    phoenix_host = getattr(settings, "PHOENIX_HOST", "localhost")
    phoenix_port = getattr(settings, "PHOENIX_PORT", 6006)
    phoenix_url = f"http://{phoenix_host}:{phoenix_port}"

    context = {
        "phoenix_url": phoenix_url,
        "phoenix_habilitado": getattr(settings, "PHOENIX_HABILITADO", False),
    }
    return render(request, "observabilidade/dashboard.html", context)


def metricas_tenant(request: HttpRequest, tenant_id: str):
    """API: metricas agregadas de um tenant."""
    from datetime import timedelta

    from django.db.models import Avg, Count, Sum
    from django.utils import timezone

    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    periodo = int(request.GET.get("dias", 7))
    inicio = timezone.now() - timedelta(days=periodo)

    custos = CustoRecurso.objects.filter(
        tenant_id=tenant_id, recurso="llm", created_at__gte=inicio
    ).aggregate(
        total_custo=Sum("custo"),
        total_tokens=Sum("quantidade"),
        total_chamadas=Count("id"),
    )

    latencias = AgentTraceEvent.objects.filter(
        tipo="llm", duracao_ms__isnull=False, created_at__gte=inicio
    ).aggregate(
        latencia_media=Avg("duracao_ms"),
    )

    return JsonResponse(
        {
            "tenant_id": tenant_id,
            "periodo_dias": periodo,
            "custos": custos,
            "latencias": latencias,
        }
    )


def metricas_agente(request: HttpRequest, agent_template_id: str):
    """API: metricas agregadas de um agente."""
    from datetime import timedelta

    from django.db.models import Avg, Count, Sum
    from django.utils import timezone

    from agente_runtime.models import AgentTraceEvent, CustoRecurso

    periodo = int(request.GET.get("dias", 7))
    inicio = timezone.now() - timedelta(days=periodo)

    custos = CustoRecurso.objects.filter(
        agent_template_id=agent_template_id,
        recurso="llm",
        created_at__gte=inicio,
    ).aggregate(
        total_custo=Sum("custo"),
        total_tokens=Sum("quantidade"),
        total_chamadas=Count("id"),
    )

    latencias = AgentTraceEvent.objects.filter(
        session__agent_template_id=agent_template_id,
        tipo="llm",
        duracao_ms__isnull=False,
        created_at__gte=inicio,
    ).aggregate(
        latencia_media=Avg("duracao_ms"),
    )

    return JsonResponse(
        {
            "agent_template_id": agent_template_id,
            "periodo_dias": periodo,
            "custos": custos,
            "latencias": latencias,
        }
    )
