# TRACE: 008-alta-coesao-baixo-acoplamento | Custos e segurança dashboard | sha256:fc9ff216
"""Views de observabilidade (custos) e segurança."""

from collections import Counter
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.utils import timezone
from django.shortcuts import render

from observabilidade.metrics import metricas_agente, metricas_modelo, custo_por_periodo

from agente_runtime.models import AgentSession, Agendamento, AgendamentoExecucao, CustoRecurso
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


@login_required
def dashboard_tarefas(request):
    """Operação & Agenda: visão consolidada de tarefas/execuções por departamento.

    Mantém contrato e dados usados pelos testes existentes (calendário semanal
    por dia da semana/horário, status, isolamento) e acrescenta KPIs, filtros,
    visão operacional (próximas/recentes/falhas 24h) e contexto mensal.
    """
    tenant = tenant_do(request)
    depto = departamento_do(request)
    e_admin = request.user.employee.is_tenant_admin

    # Cores por status (Tailwind) - incluem tokens esperados pelos testes
    CORES_STATUS = {
        "COMPLETED": "bg-success-vibrant/10 text-success-ink border border-success-vibrant/30",
        "FAILED": "bg-error/10 text-error-ink border border-error/30",
        "RUNNING": "bg-warning-amber/10 text-warning-ink border border-warning-amber/30",
        "PENDING": "bg-surface-container-high text-on-surface-variant border border-border-muted bg-gray-50",
    }

    # Horários do calendário (08:00 às 18:00, de 1 em 1 hora)
    HORARIOS = [f"{h:02d}:00" for h in range(8, 19)]

    # Dias da semana: número (1=Seg a 7=Dom) e nome abreviado
    DIAS_SEMANA = [
        ("1", "Seg"),
        ("2", "Ter"),
        ("3", "Qua"),
        ("4", "Qui"),
        ("5", "Sex"),
        ("6", "Sáb"),
        ("7", "Dom"),
    ]

    queryset = (
        Agendamento.objects.select_related("agent_template", "agent_template__department")
        .prefetch_related("execucoes")
        .all()
    )
    if not e_admin:
        queryset = queryset.filter(agent_template__department=depto)

    agendamentos = queryset.order_by("hora", "minuto", "nome")

    # Monta dados para o calendário: cada agendamento com sua última execução
    tarefas_all = []
    for ag in agendamentos:
        ultima_execucao = (
            AgendamentoExecucao.objects.filter(agendamento=ag).order_by("-iniciada_em").first()
        )
        if ultima_execucao:
            status_execucao = ultima_execucao.status
            resultado = (ultima_execucao.resultado or "")[:200]
            if ultima_execucao.iniciada_em and ultima_execucao.terminada_em:
                delta = ultima_execucao.terminada_em - ultima_execucao.iniciada_em
                duracao = int(delta.total_seconds())
            else:
                duracao = None
            iniciada_em = ultima_execucao.iniciada_em
        else:
            status_execucao = "PENDING"
            resultado = ""
            duracao = None
            iniciada_em = None

        tarefas_all.append(
            {
                "id": ag.id,
                "agente_id": ag.agent_template.id,
                "nome": ag.nome,
                "agente": ag.agent_template.name,
                "departamento": ag.agent_template.department.name,
                "gatilho": ag.get_gatilho_tipo_display(),
                "gatilho_tipo": ag.gatilho_tipo,
                "horario": f"{ag.hora:02d}:{ag.minuto:02d}",
                "dia_semana": str(ag.dias[0]) if ag.dias else "1",
                "dias_nomes": ag.dias_semana_display,
                "status": status_execucao,
                "cor_status": CORES_STATUS.get(status_execucao, CORES_STATUS["PENDING"]),
                "resultado": resultado,
                "duracao": duracao,
                "iniciada_em": iniciada_em,
                "is_active": ag.is_active,
                "next_run_at": ag.next_run_at,
                "last_run_at": ag.last_run_at,
            }
        )

    status_contagem = Counter(t["status"] for t in tarefas_all)

    # Filtro por status (operacional)
    filtro_status = (request.GET.get("status") or "").upper()
    if filtro_status in {"COMPLETED", "FAILED", "RUNNING", "PENDING"}:
        tarefas = [t for t in tarefas_all if t["status"] == filtro_status]
    else:
        filtro_status = ""
        tarefas = list(tarefas_all)

    # Índice de tarefas por (horario, dia_semana) para o grid semanal (compat)
    tarefas_por_celula: dict[tuple[str, str], list[dict]] = {}
    for t in tarefas:
        chave = (t["horario"], t["dia_semana"])
        tarefas_por_celula.setdefault(chave, []).append(t)

    agora = timezone.now()
    hoje = timezone.localdate()
    mes_label = agora.strftime("%m/%Y")

    # KPIs operacionais
    agendamentos_base = Agendamento.objects.filter(agent_template__department__tenant=tenant)
    if not e_admin:
        agendamentos_base = agendamentos_base.filter(agent_template__department=depto)
    exec_base = AgendamentoExecucao.objects.filter(
        agendamento__agent_template__department__tenant=tenant
    )
    if not e_admin:
        exec_base = exec_base.filter(agendamento__agent_template__department=depto)

    kpis = {
        "ativas": agendamentos_base.filter(is_active=True).count(),
        "em_execucao": exec_base.filter(status="RUNNING").count(),
        "falhas_24h": exec_base.filter(
            status="FAILED", iniciada_em__gte=agora - timedelta(hours=24)
        ).count(),
        "proximas_hoje": agendamentos_base.filter(is_active=True, next_run_at__date=hoje).count(),
    }

    proximas = list(
        agendamentos_base.filter(is_active=True, next_run_at__gte=agora)
        .select_related("agent_template")
        .order_by("next_run_at")[:8]
    )
    recentes_exec = list(
        exec_base.select_related("agendamento", "agendamento__agent_template").order_by(
            "-iniciada_em"
        )[:8]
    )

    return render(
        request,
        "interface_no_code/painel/dashboard_tarefas.html",
        {
            "tenant": tenant,
            "depto": depto,
            "e_admin": e_admin,
            "tarefas": tarefas,
            "tarefas_todas": tarefas_all,
            "horarios": HORARIOS,
            "dias_semana": DIAS_SEMANA,
            "tarefas_por_celula": tarefas_por_celula,
            "total_tarefas": len(tarefas_all),
            "total_completed": status_contagem.get("COMPLETED", 0),
            "total_failed": status_contagem.get("FAILED", 0),
            "total_running": status_contagem.get("RUNNING", 0),
            "total_pending": status_contagem.get("PENDING", 0),
            "filtro_status": filtro_status,
            "kpis": kpis,
            "proximas": proximas,
            "recentes_exec": recentes_exec,
            "hoje": hoje,
            "mes_label": mes_label,
        },
    )
