# TRACE: 008-alta-coesao-baixo-acoplamento | `home`, `painel_executivo` | sha256:163af8c5
"""Views de dashboard: home e painel executivo.

Este módulo contém as views do dashboard principal (home) e do painel executivo.
Responsabilidade: Dashboard de métricas, custos, tokens, atividades recentes, painel executivo.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.shortcuts import render
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate, SessionStep, CustoRecurso
from billing_byok.models import TenantModelConfig

logger = logging.getLogger(__name__)

CORES_PROVEDOR = {
    "openai": "#10b981",
    "anthropic": "#6366f1",
    "google": "#f59e0b",
    "mistral": "#ec4899",
    "deepseek": "#06b6d4",
    "outro": "#94a3b8",
}


def _coletar_tokens_por_dia(tenant, provedores_ativos: set[str], hoje, dias_semana_nomes):
    """Soma tokens de LLM por dia e provedor em uma única consulta.

    Antes, o dashboard rodava um ``aggregate`` por provedor e por dia
    (7 × N consultas). A agregação única devolve o mesmo resultado — inclusive
    o ``icontains`` que pode casar mais de um provedor — com uma varredura.
    """
    from django.db.models.functions import TruncDate

    from agente_runtime.models import CustoRecurso

    inicio = hoje - timedelta(days=6)
    linhas = (
        CustoRecurso.objects.filter(
            tenant=tenant,
            recurso="llm",
            created_at__date__gte=inicio,
            created_at__date__lte=hoje,
        )
        .annotate(dia=TruncDate("created_at"))
        .values("dia", "provedor")
        .annotate(total=Sum("quantidade"))
    )

    por_dia: dict = {}
    for linha in linhas:
        dia = linha["dia"]
        # SQLite devolve datetime; Postgres devolve date. Normaliza a chave.
        if hasattr(dia, "date"):
            dia = dia.date()
        por_dia.setdefault(dia, []).append(
            ((linha["provedor"] or "").lower(), float(linha["total"] or 0))
        )

    dias_dados = []
    max_tokens_dia = 1
    for i in range(6, -1, -1):
        dia_dt = hoje - timedelta(days=i)
        linhas_dia = por_dia.get(dia_dt, [])

        por_provedor = {}
        for p in provedores_ativos:
            tokens = sum(qtd for prov, qtd in linhas_dia if p in prov)
            if tokens > 0:
                por_provedor[p] = tokens

        # "outros" = tudo que não se encaixa nos provedores conhecidos
        tokens_outros = sum(
            qtd for prov, qtd in linhas_dia if not any(p in prov for p in provedores_ativos)
        )
        if tokens_outros > 0:
            por_provedor["outro"] = tokens_outros

        total_dia = sum(por_provedor.values())
        if total_dia > max_tokens_dia:
            max_tokens_dia = total_dia

        dias_dados.append(
            {
                "dia": dias_semana_nomes[dia_dt.weekday()],
                "data": dia_dt.strftime("%d/%m"),
                "por_provedor": por_provedor,
                "total": total_dia,
            }
        )

    return dias_dados, max_tokens_dia


@login_required
def home(request):
    """Dashboard do funcionário: resumo do tenant e dados reais de uso e atividades."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    hoje = timezone.now().date()
    dias_semana_nomes = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]

    # Buscar modelos configurados do tenant para legendas dinâmicas
    provedores_ativos = {
        p.lower()
        for p in TenantModelConfig.objects.filter(tenant=tenant, is_active=True).values_list(
            "provider", flat=True
        )
        if p
    }

    # Se não houver modelos configurados, buscar dos dados
    if not provedores_ativos:
        from agente_runtime.models import CustoRecurso

        ultimos_provedores = (
            CustoRecurso.objects.filter(tenant=tenant, recurso="llm")
            .values_list("provedor", flat=True)
            .distinct()[:10]
        )
        for p in ultimos_provedores:
            if p:
                provedores_ativos.add(p.split("/")[0].lower() if "/" in p else p.lower())

    # Coletar dados dos últimos 7 dias (uma única consulta de agregação)
    dias_dados, max_tokens_dia = _coletar_tokens_por_dia(
        tenant, provedores_ativos, hoje, dias_semana_nomes
    )

    # Calcular porcentagens relativas de altura para as barras do gráfico
    for item in dias_dados:
        if max_tokens_dia > 0 and item["total"] > 0:
            altura_total_pct = min(80.0, (item["total"] / max_tokens_dia) * 80.0)
            item["barras"] = []
            for provedor, tokens in item["por_provedor"].items():
                pct = round(altura_total_pct * (tokens / item["total"]), 1)
                cor = CORES_PROVEDOR.get(provedor, "#94a3b8")
                nome = provedor.capitalize()
                item["barras"].append(
                    {"provedor": provedor, "nome": nome, "cor": cor, "pct": pct, "tokens": tokens}
                )
        else:
            item["barras"] = []

    # Legenda dinâmica para o template
    modelos_legenda = []
    for p in sorted(provedores_ativos):
        modelos_legenda.append(
            {
                "nome": p.capitalize(),
                "cor": CORES_PROVEDOR.get(p, "#94a3b8"),
            }
        )

    # Atividades recentes reais: últimos passos de sessões e pedidos de aprovação
    from interface_no_code.models import ApprovalRequest

    atividades_recentes = []

    # Passos de sessão executados recentes
    passos = (
        SessionStep.objects.filter(session__employee__department__tenant=tenant)
        .select_related("session__agent_template", "session__employee")
        .order_by("-created_at")[:10]
    )
    for p in passos:
        atividades_recentes.append(
            {
                "tipo": "step",
                "agente": p.session.agent_template.name,
                "descricao": f"executou ação '{p.action}'" + (f" ({p.tool})" if p.tool else ""),
                "criado_em": p.created_at,
                "status": p.status,
            }
        )

    # Pedidos de aprovação recentes
    aprovacoes = (
        ApprovalRequest.objects.filter(employee__department__tenant=tenant)
        .select_related("session__agent_template")
        .order_by("-decided_at", "-id")[:10]
    )
    for a in aprovacoes:
        desc_status = (
            "aguarda aprovação"
            if a.status == "PENDING"
            else f"pedido {a.get_status_display().lower()}"
        )
        atividades_recentes.append(
            {
                "tipo": "approval",
                "agente": a.session.agent_template.name,
                "descricao": f"{a.action_description} ({desc_status}).",
                "criado_em": a.decided_at or a.session.created_at,
                "status": a.status,
                "is_pending": a.status == "PENDING",
            }
        )

    # Ordenar atividades por data de criação decrescente e pegar as 10 mais recentes
    atividades_recentes.sort(key=lambda x: x["criado_em"], reverse=True)
    atividades_recentes = atividades_recentes[:10]

    from multi_tenant.models import ExecutionRequest

    pendentes_execucao_qs = ExecutionRequest.objects.filter(
        tenant=tenant,
        department=request.user.employee.department,
        status="pending_policy",
        approval_required=True,
    )
    pendentes_execucao = pendentes_execucao_qs.count()

    # Métricas macro de negócio
    mes_atual = timezone.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    custo_mes = (
        CustoRecurso.objects.filter(tenant=tenant, created_at__gte=mes_atual).aggregate(
            total=Sum("custo")
        )["total"]
        or 0
    )
    total_tokens = (
        CustoRecurso.objects.filter(tenant=tenant).aggregate(total=Sum("quantidade"))["total"] or 0
    )
    sessoes_mes = AgentSession.objects.filter(
        employee__department__tenant=tenant, created_at__gte=mes_atual
    ).count()

    # Taxa de aprovação (sessões completadas / total)
    sessoes_total = AgentSession.objects.filter(employee__department__tenant=tenant).count()
    sessoes_completadas = AgentSession.objects.filter(
        employee__department__tenant=tenant, status="COMPLETED"
    ).count()
    taxa_aprovacao = (sessoes_completadas / sessoes_total * 100) if sessoes_total > 0 else 0

    # Total de agentes ativos
    agentes_ativos = AgentTemplate.objects.filter(
        department__tenant=tenant, life_status__in=["PRONTO", "ATIVO"]
    ).count()

    pendentes_total = (
        ApprovalRequest.objects.filter(employee=request.user.employee, status="PENDING").count()
        + pendentes_execucao
    )

    # Fila "precisa de você" (agregação priorizada, best-effort)
    from django.urls import reverse as _reverse

    precisa_de_voce = []
    if pendentes_total:
        precisa_de_voce.append(
            {
                "tipo": "aprovacao",
                "prioridade": "alta",
                "titulo": f"{pendentes_total} aprovação(ões) pendente(s)",
                "descricao": "Decisões aguardando sua ação no Inbox.",
                "url": _reverse("interface_no_code:inbox_aprovacao"),
                "cta": "Abrir Inbox",
            }
        )

    sessoes_falhas = (
        AgentSession.objects.filter(employee__department__tenant=tenant, status="FAILED")
        .select_related("agent_template")
        .order_by("-created_at")[:3]
    )
    for s in sessoes_falhas:
        precisa_de_voce.append(
            {
                "tipo": "chat_falha",
                "prioridade": "media",
                "titulo": "Conversa com falha",
                "descricao": f"{s.agent_template.name}: verifique e tente novamente.",
                "url": _reverse("interface_no_code:chat_agente_sessao", args=[s.id]),
                "cta": "Abrir conversa",
            }
        )

    try:
        from agente_runtime.models import AgendamentoExecucao

        exec_falhas = (
            AgendamentoExecucao.objects.filter(
                agendamento__agent_template__department__tenant=tenant, status="FAILED"
            )
            .select_related("agendamento")
            .order_by("-created_at")[:3]
        )
        for ex in exec_falhas:
            precisa_de_voce.append(
                {
                    "tipo": "tarefa_falha",
                    "prioridade": "media",
                    "titulo": "Tarefa com falha",
                    "descricao": f"{ex.agendamento.nome}: execução precisa de atenção.",
                    "url": _reverse("interface_no_code:dashboard_tarefas"),
                    "cta": "Ver operação",
                }
            )
    except Exception:
        pass

    context = {
        "tenant": tenant,
        "agentes": AgentTemplate.objects.filter(department__tenant=tenant).count(),
        "agentes_ativos": agentes_ativos,
        "sessoes": AgentSession.objects.filter(
            employee__department__tenant=tenant, employee=request.user.employee
        ).count(),
        "sessoes_mes": sessoes_mes,
        "pendentes": pendentes_total,
        "custo_mes": float(custo_mes),
        "total_tokens": total_tokens,
        "taxa_aprovacao": taxa_aprovacao,
        "dias_dados": dias_dados,
        "max_tokens_label": f"{int(max_tokens_dia):,}" if max_tokens_dia > 1 else "100",
        "meio_tokens_label": f"{int(max_tokens_dia / 2):,}" if max_tokens_dia > 1 else "50",
        "modelos_legenda": modelos_legenda,
        "atividades_recentes": atividades_recentes,
        "precisa_de_voce": precisa_de_voce,
    }
    return render(request, "interface_no_code/home.html", context)


@login_required
def painel_executivo(request):
    """Painel executivo por departamento e recurso com agregações de risco e fila."""
    tenant = getattr(request, "tenant", None)
    if tenant is None:
        return render(request, "interface_no_code/erro_tenant.html", status=403)

    # Agregacao por departamento
    from multi_tenant.models import ExecutionRequest

    departamentos = (
        ExecutionRequest.objects.filter(tenant=tenant)
        .values("department__id", "department__name")
        .annotate(
            total=Count("id"),
            pending=Count("id", filter=Q(status="pending_policy")),
            high_risk=Count("id", filter=Q(risk_level="high")),
            critical_risk=Count("id", filter=Q(risk_level="critical")),
        )
        .order_by("-pending")
    )

    # Top recursos com pedidos pendentes
    recursos = (
        ExecutionRequest.objects.filter(tenant=tenant)
        .values("resource_scope__id", "resource_scope__name")
        .annotate(pending=Count("id", filter=Q(status="pending_policy")))
        .order_by("-pending")[:10]
    )

    return render(
        request,
        "interface_no_code/painel_executivo.html",
        {
            "departamentos": list(departamentos),
            "recursos": list(recursos),
        },
    )
