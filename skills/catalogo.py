# TRACE: 008-alta-coesao-baixo-acoplamento | Catálogo de Agentes — marketplace de templates de agentes. | sha256:c7c05bc3
"""Catálogo de Agentes — marketplace de templates de agentes.

Fornece CRUD, busca, import/export e controle de permissões para
um catálogo de templates de agentes compartilháveis.

Uso:
    from skills.catalogo import listar_catalogo, buscar_catalogo

    entries = listar_catalogo(tenant_id="uuid", nivel="enterprise")
    resultados = buscar_catalogo("vendas", tenant_id="uuid")
"""

import json
import logging

logger = logging.getLogger(__name__)


def listar_catalogo(
    tenant_id: str,
    nivel: str | None = None,
    employee_id: str | None = None,
    tags: list[str] | None = None,
) -> list:
    """Lista entradas do catálogo com filtros.

    Args:
        tenant_id: ID do tenant
        nivel: Filtro por nível (public, enterprise, department, private)
        employee_id: ID do employee (para filtrar private)
        tags: Filtro por tags

    Returns:
        Lista de AgentCatalogEntry
    """
    from skills.models import AgentCatalogEntry

    queryset = AgentCatalogEntry.objects.filter(tenant_id=tenant_id)

    if nivel:
        queryset = queryset.filter(nivel=nivel)

    if nivel == "private" and employee_id:
        queryset = queryset.filter(autor_id=employee_id)

    if tags:
        for tag in tags:
            queryset = queryset.filter(tags__contains=[tag])

    return list(queryset.select_related("template", "autor"))


def buscar_catalogo(
    termo: str,
    tenant_id: str,
    nivel: str | None = None,
) -> list:
    """Busca full-text no catálogo.

    Args:
        termo: Termo de busca
        tenant_id: ID do tenant
        nivel: Filtro por nível

    Returns:
        Lista de AgentCatalogEntry ordenada por relevância
    """
    from django.db.models import Q
    from skills.models import AgentCatalogEntry

    queryset = AgentCatalogEntry.objects.filter(tenant_id=tenant_id)

    if nivel:
        queryset = queryset.filter(nivel=nivel)

    # Busca em nome e descrição
    queryset = queryset.filter(Q(nome__icontains=termo) | Q(descricao__icontains=termo))

    # Busca em tags (filtragem em Python para compatibilidade com SQLite)
    resultados = [e for e in queryset if termo.lower() in [t.lower() for t in (e.tags or [])]]

    # Se encontrou por tags, retorna; senão retorna queryset normal
    if resultados:
        return resultados

    return list(queryset.select_related("template", "autor"))


def exportar_catalogo(entry_id: str) -> dict:
    """Exporta uma entrada do catálogo como JSON.

    Args:
        entry_id: ID da entrada

    Returns:
        Dict no formato de importação
    """
    from skills.models import AgentCatalogEntry

    try:
        entry = AgentCatalogEntry.objects.select_related("template").get(id=entry_id)
    except AgentCatalogEntry.DoesNotExist:
        return {"erro": f"Entrada {entry_id} não encontrada"}

    template = entry.template

    return {
        "versao": 1,
        "agente": {
            "nome": template.name,
            "role": template.role,
            "persona_prompt": template.persona_prompt,
            "blueprint": template.blueprint,
            "tool_allowlist": template.tool_allowlist,
            "gates_config": template.gates_config,
            "model_config": {
                "temperature": template.temperature,
                "top_p": template.top_p,
                "max_tokens": template.max_tokens,
            },
        },
        "catalogo": {
            "nome": entry.nome,
            "descricao": entry.descricao,
            "nivel": entry.nivel,
            "tags": entry.tags,
        },
    }


def importar_catalogo(
    dados: dict,
    tenant_id: str,
    employee_id: str,
) -> dict:
    """Importa um agente a partir de JSON.

    Args:
        dados: Dict no formato de exportação
        tenant_id: ID do tenant
        employee_id: ID do employee

    Returns:
        Dict com 'id' (UUID) ou 'erro'
    """
    from agente_runtime.models import AgentTemplate
    from multi_tenant.models import Employee
    from skills.models import AgentCatalogEntry

    # Validar formato
    if "agente" not in dados:
        return {"erro": "JSON deve conter chave 'agente'"}

    agente_dados = dados["agente"]
    catalogo_dados = dados.get("catalogo", {})

    # Buscar employee
    try:
        employee = Employee.objects.get(id=employee_id)
    except Employee.DoesNotExist:
        return {"erro": "Employee não encontrado"}

    # Criar AgentTemplate
    model_config = agente_dados.get("model_config", {})
    template = AgentTemplate.objects.create(
        name=agente_dados.get("nome", "Agente Importado"),
        role=agente_dados.get("role", ""),
        persona_prompt=agente_dados.get("persona_prompt", ""),
        blueprint=agente_dados.get("blueprint", "react_loop"),
        tool_allowlist=agente_dados.get("tool_allowlist", []),
        gates_config=agente_dados.get("gates_config", {}),
        temperature=model_config.get("temperature", 0.7),
        top_p=model_config.get("top_p", 1.0),
        max_tokens=model_config.get("max_tokens", 4096),
        department=employee.department,
        created_by=employee,
    )

    # Criar entrada no catálogo
    entry = AgentCatalogEntry.objects.create(
        nome=catalogo_dados.get("nome", template.name),
        descricao=catalogo_dados.get("descricao", ""),
        nivel=catalogo_dados.get("nivel", "enterprise"),
        tags=catalogo_dados.get("tags", []),
        template=template,
        autor=employee,
        tenant_id=tenant_id,
    )

    return {"id": str(entry.id), "template_id": str(template.id)}
