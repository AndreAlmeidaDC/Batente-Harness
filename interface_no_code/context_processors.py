# TRACE: 008-alta-coesao-baixo-acoplamento | Context processors da interface no-code. | sha256:e6f0bece
"""Context processors da interface no-code.

Fornece a árvore hierárquica Empresa → Departamentos → Agentes para a
navegação lateral (organograma).
"""


def organograma(request):
    """Árvore de departamentos e agentes do tenant do usuário logado."""
    tree = []
    emp = getattr(request.user, "employee", None)
    if not (request.user.is_authenticated and emp):
        return {"organograma": tree}

    tenant = emp.department.tenant
    from agente_runtime.models import AgentTemplate
    from multi_tenant.models import Department

    departamentos = list(Department.objects.filter(tenant=tenant).order_by("name"))
    agentes_por_depto = {}
    for template in AgentTemplate.objects.filter(department__tenant=tenant).order_by(
        "department_id", "name"
    ):
        agentes_por_depto.setdefault(template.department_id, []).append(template)

    for depto in departamentos:
        tree.append(
            {
                "nome": depto.name,
                "supervisor": depto.supervisor_agent.name if depto.supervisor_agent else None,
                "agentes": [
                    {
                        "id": a.id,
                        "nome": a.name,
                        "cargo": a.role or "—",
                        "status": a.life_status,
                    }
                    for a in agentes_por_depto.get(depto.id, [])
                ],
            }
        )
    return {"organograma": tree}
