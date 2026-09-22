"""Montagem das ferramentas de um agente para o runtime.

Junta as ferramentas do ToolBus (allowlist imposta em codigo) com as
ferramentas MCP vinculadas ao agente (biblioteca da empresa), as
tools REST configuradas no tenant e as tools de plugins ativos.
Retorna a lista de tools LangChain usada no ``bind_tools`` e no ToolNode.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def montar_tools(agente, contexto: dict) -> list:
    """Monta as tools LangChain do agente para a sessao em execucao.

    Args:
        agente: instancia de ``agente_runtime.AgentTemplate``.
        contexto: dict com session, turn, tenant_id, department_id, employee_id.

    Returns:
        Lista de tools LangChain (ToolBus + REST + MCP + Plugins).
    """
    from ferramentas.bridge_mcp import tools_mcp_para_agente
    from ferramentas.rest_bridge import carregar_rest_tools
    from ferramentas.toolbus import ToolBus, ToolEspec
    from langchain_core.tools import StructuredTool

    bus = ToolBus(contexto)
    tools = bus.tools_langchain(agente.tool_allowlist)

    # Tools REST do tenant
    tenant_id = contexto.get("tenant_id")
    if tenant_id:
        try:
            rest_specs = carregar_rest_tools(tenant_id)
            for spec in rest_specs:
                tools.append(bus._como_tool(spec))
        except Exception as exc:
            logger.warning("Erro ao carregar REST tools: %s", exc)

    # Tools de plugins ativos
    tools += _tools_de_plugins(agente, contexto)

    # Tools MCP vinculadas ao agente
    tools += tools_mcp_para_agente(agente, tenant_id=tenant_id or "")

    logger.info("[tools] Agente '%s' | %d ferramentas carregadas", agente.name, len(tools))
    return tools


def _tools_de_plugins(agente, contexto: dict) -> list:
    """Carrega tools dos plugins ativos vinculados ao agente."""
    from ferramentas.toolbus import ToolBus

    tenant_id = contexto.get("tenant_id")
    department_id = contexto.get("department_id")

    try:
        from plugin.services.plugin_loader import plugin_tool_loader
        plugin_tool_specs = plugin_tool_loader.get_plugin_tools(tenant_id, department_id)
    except Exception as exc:
        logger.warning("Erro ao carregar plugin tools: %s", exc)
        return []

    if not plugin_tool_specs:
        return []

    bus = ToolBus(contexto)
    tools = []

    for spec_dict in plugin_tool_specs:
        try:
            spec = ToolEspec(
                nome=spec_dict["nome"],
                descricao=spec_dict["descricao"],
                esquema=spec_dict["esquema"],
                funcao=spec_dict["funcao"],
                categoria=spec_dict.get("categoria", "plugin"),
                requer_aprovacao=spec_dict.get("requer_aprovacao", False),
            )

            # Verifica allowlist — plugins tools seguem mesma regra
            allowlist = agente.tool_allowlist or []
            if allowlist and spec.nome not in allowlist:
                continue

            tools.append(bus._como_tool(spec))
            logger.debug("Plugin tool carregada: %s (plugin=%s)", spec.nome, spec_dict.get("plugin_name"))

        except Exception as exc:
            logger.warning("Erro ao montar plugin tool %s: %s", spec_dict.get("nome"), exc)

    logger.info("Plugin tools carregadas: %d", len(tools))
    return tools
