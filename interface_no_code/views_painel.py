# TRACE: 008-alta-coesao-baixo-acoplamento | Custos e segurança dashboard | sha256:360e5b3d
"""Views de observabilidade (custos) e segurança."""

from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone
from django.shortcuts import render

from observabilidade.metrics import metricas_agente, metricas_modelo, custo_por_periodo

from agente_runtime.models import AgentSession, CustoRecurso
from interface_no_code.permissoes_ui import (
    departamento_do,
    requerir_supervisor,
    requerir_tenant_admin,
    tenant_do,
)
from permissoes.models import SandboxInstance, SecurityEvent


@requerir_supervisor
def painel_custos(request):
    """Dashboard de custo e tokens do tenant (ou departamento p/ supervisor)."""
    tenant = tenant_do(request)
    depto = departamento_do(request)
    e_admin = request.user.employee.is_tenant_admin

    custos = CustoRecurso.objects.filter(tenant=tenant)
    sessoes = AgentSession.objects.filter(employee__department__tenant=tenant)

    if not e_admin:
        custos = custos.filter(department=depto)
        sessoes = sessoes.filter(employee__department=depto)

    mes_atual = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    custo_mes = custos.filter(created_at__gte=mes_atual).aggregate(total=Sum("custo"))["total"] or 0
    custo_total = custos.aggregate(total=Sum("custo"))["total"] or 0
    total_tokens = custos.aggregate(total=Sum("quantidade"))["total"] or 0
    cache_hit_rate = 0

    por_recurso = list(custos.values("recurso").annotate(total=Sum("custo")).order_by("-total"))
    por_departamento = list(
        CustoRecurso.objects.filter(tenant=tenant)
        .values("department__name")
        .annotate(total=Sum("custo"))
        .order_by("-total")
    )
    por_agente = list(
        custos.values("agent_template__name")
        .annotate(total=Sum("custo"), tokens=Sum("quantidade"))
        .order_by("-total")
    )

    por_dia = []
    for dia in range(6, -1, -1):
        inicio = (timezone.now() - timedelta(days=dia)).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        fim = inicio + timedelta(days=1)
        total = (
            custos.filter(created_at__gte=inicio, created_at__lt=fim).aggregate(t=Sum("custo"))["t"]
            or 0
        )
        por_dia.append({"dia": inicio.strftime("%d/%m"), "custo": float(total)})

    max_custo = max([float(d["custo"]) for d in por_dia] or [0]) or 1

    context = {
        "tenant": tenant,
        "e_admin": e_admin,
        "sessoes_total": sessoes.count(),
        "sessoes_mes": sessoes.filter(created_at__gte=mes_atual).count(),
        "custo_total": custo_total,
        "custo_mes": custo_mes,
        "total_tokens": total_tokens,
        "cache_hit_rate": cache_hit_rate,
        "por_recurso": por_recurso,
        "por_departamento": por_departamento,
        "por_agente": por_agente,
        "por_dia": por_dia,
        "max_custo": max_custo,
        "metricas_modelo": metricas_modelo(str(tenant.id), dias=30),
    }
    return render(request, "interface_no_code/painel/custos.html", context)


@requerir_tenant_admin
def painel_seguranca(request):
    """Eventos de segurança e instâncias de sandbox do tenant."""
    tenant = tenant_do(request)
    sessoes = AgentSession.objects.filter(employee__department__tenant=tenant)
    eventos = SecurityEvent.objects.filter(session__in=sessoes).order_by("-created_at")[:200]
    sandboxes = SandboxInstance.objects.filter(session__in=sessoes).order_by("-provisioned_at")[
        :200
    ]
    return render(
        request,
        "interface_no_code/painel/seguranca.html",
        {"eventos": eventos, "sandboxes": sandboxes, "tenant": tenant},
    )
