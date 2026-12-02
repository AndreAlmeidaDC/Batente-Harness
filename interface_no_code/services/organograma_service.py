# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de geração do Organograma PME (Equipe Digital). | sha256:60c5e5dc
"""Serviço de geração do Organograma PME (Equipe Digital)."""

from typing import Any

from agente_runtime.models import AgentTemplate
from multi_tenant.models import Department, Tenant


def _formatar_agente(agente: AgentTemplate) -> dict[str, Any]:
    if not agente:
        return None
    gestor = getattr(agente, "agente_gestor", None)
    return {
        "id": str(agente.id),
        "nome": agente.name,
        "cargo": agente.role,
        "status": agente.life_status,
        "status_display": agente.get_life_status_display(),
        "agente_gestor_id": str(gestor.id) if gestor else "",
        "agente_gestor_nome": gestor.name if gestor else "",
    }


def gerar_arvore_equipe(tenant_id: str) -> dict[str, Any]:
    """
    Constrói a árvore do organograma filtrada pelo tenant ativo.

    A raiz é o Tenant.
    Os nós de primeiro nível são os Departamentos.
    Dentro de cada departamento há o Gestor (supervisor_agent) e a lista de Operadores.
    """
    tenant = Tenant.objects.get(pk=tenant_id)

    arvore = {"tenant": tenant.name, "departamentos": []}

    # Isola por tenant nativamente
    departamentos = Department.objects.tenant(tenant_id).order_by("name")

    for dept in departamentos.select_related("supervisor_agent__agente_gestor"):
        gestor = dept.supervisor_agent

        # Filtra agentes do departamento, excluindo o gestor (se existir)
        qs_operadores = AgentTemplate.objects.filter(department=dept).select_related(
            "agente_gestor"
        )
        if gestor:
            qs_operadores = qs_operadores.exclude(pk=gestor.pk)

        operadores = qs_operadores.order_by("name")

        dept_data = {
            "id": str(dept.id),
            "nome": dept.name,
            "descricao": dept.description,
            "gestor": _formatar_agente(gestor),
            "operadores": [_formatar_agente(op) for op in operadores],
        }
        arvore["departamentos"].append(dept_data)

    return arvore
