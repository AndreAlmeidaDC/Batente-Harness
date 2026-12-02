# TRACE: 008-alta-coesao-baixo-acoplamento | Métricas de supervisão de departamento (tool ''supervisao_departamento''). | sha256:bfc6b7c6
"""Métricas de supervisão de departamento (tool ``supervisao_departamento``).

Agente supervisor consulta métricas operacionais do departamento: sessões
em andamento, custos acumulados, aprovações pendentes e status dos agentes.
Somente leitura; serve de insumo para o agente que coordena o depto.
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

logger = logging.getLogger(__name__)

METRICAS = {
    "sessoes": "Resumo de sessões de agentes do departamento.",
    "custos": "Custos de recursos acumulados por agente do departamento.",
    "aprovacoes": "Aprovações humanas pendentes no departamento.",
    "agentes": "Status do ciclo de vida dos agentes do departamento.",
}


def listar_metricas() -> list[dict]:
    """Descreve as métricas disponíveis para o agente supervisor."""
    return [{"metrica": nome, "descricao": desc} for nome, desc in METRICAS.items()]


def consultar(*, department_id: str, metrica: str) -> dict:
    """Consulta uma métrica operacional do departamento."""
    from agente_runtime.models import AgentTemplate, AgentTraceEvent, CustoRecurso
    from interface_no_code.models import ApprovalRequest

    if metrica == "sessoes":
        agora = timezone.now()
        desde = agora - timedelta(days=7)
        sessoes = AgentTraceEvent.objects.filter(session__employee__department_id=department_id)
        aprovacoes = ApprovalRequest.objects.filter(
            session__employee__department_id=department_id, status="PENDING"
        ).count()
        return {
            "periodo": "últimos 7 dias",
            "execucoes_totais": sessoes.count(),
            "aprovacoes_pendentes": aprovacoes,
            "ultima_semana": sessoes.filter(created_at__gte=desde).count(),
        }

    if metrica == "custos":
        custos = (
            CustoRecurso.objects.filter(department_id=department_id)
            .values("recurso")
            .annotate(total=Sum("custo"))
        )
        custos_lista = [
            {"recurso": c["recurso"], "custo_total": float(c["total"] or 0)} for c in custos
        ]
        total = sum(c["custo_total"] for c in custos_lista)
        return {"total_usd": total, "por_recurso": custos_lista}

    if metrica == "aprovacoes":
        pendentes = ApprovalRequest.objects.filter(
            session__employee__department_id=department_id, status="PENDING"
        ).select_related("session", "session__agent_template")[:10]
        return {
            "pendentes": [
                {
                    "agente": a.session.agent_template.name,
                    "descricao": a.action_description[:200],
                    "solicitada_em": a.created_at.isoformat() if a.created_at else None,
                }
                for a in pendentes
            ],
            "total_pendentes": ApprovalRequest.objects.filter(
                session__employee__department_id=department_id, status="PENDING"
            ).count(),
        }

    if metrica == "agentes":
        agentes = AgentTemplate.objects.filter(department_id=department_id)
        por_status: dict[str, int] = {}
        for status in agentes.values_list("life_status", flat=True):
            por_status[status] = por_status.get(status, 0) + 1
        return {
            "total_agentes": agentes.count(),
            "por_status": por_status,
            "supervisor": agentes.filter(is_active=True).count(),
        }

    return {"erro": f"Métrica desconhecida: {metrica}. Opções: {', '.join(METRICAS)}"}
