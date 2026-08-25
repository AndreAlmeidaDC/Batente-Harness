"""Template tags para onboarding guiado."""

from django import template

register = template.Library()


@register.inclusion_tag("interface_no_code/components/onboarding_checklist.html")
def onboarding_checklist(user):
    """Renderiza checklist de onboarding baseado no progresso do usuario."""
    employee = getattr(user, "employee", None)
    if not employee:
        return {"items": [], "completou": False}

    tenant = employee.department.tenant if employee.department else None
    if not tenant:
        return {"items": [], "completou": False}

    from agente_runtime.models import AgentTemplate
    from ferramentas.models import RestToolConfig
    from billing_byok.models import TenantModelConfig
    from rag.models import RagDocumento

    tem_depto = employee.department is not None
    tem_llm = TenantModelConfig.objects.filter(tenant=tenant).exists()
    tem_agente = AgentTemplate.objects.filter(department__tenant=tenant).exists()
    tem_tool = RestToolConfig.objects.filter(tenant=tenant).exists()
    tem_rag = RagDocumento.objects.filter(tenant=tenant).exists()

    items = [
        {"label": "Departamento criado", "ok": tem_depto, "url": "/governanca/departamentos/novo/"},
        {"label": "Modelo LLM configurado", "ok": tem_llm, "url": "/billing/llm/novo/"},
        {"label": "Primeiro agente criado", "ok": tem_agente, "url": "/designer/novo/"},
        {"label": "Ferramenta REST adicionada", "ok": tem_tool, "url": "/tools-rest/nova/"},
        {"label": "Documento no Knowledge Base", "ok": tem_rag, "url": "/conhecimento/enviar/"},
    ]

    completou = all(item["ok"] for item in items)
    return {"items": items, "completou": completou}
