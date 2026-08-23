"""Montagem das ferramentas de um agente para o runtime.

Junta as ferramentas do ToolBus (allowlist imposta em codigo) com as
ferramentas MCP vinculadas ao agente (biblioteca da empresa) e as
tools REST configuradas no tenant. Retorna a lista de tools LangChain
usada no ``bind_tools`` e no ToolNode.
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
        Lista de tools LangChain (ToolBus + MCP + REST).
    """
    from ferramentas.bridge_mcp import tools_mcp_para_agente
    from ferramentas.rest_bridge import carregar_rest_tools
    from ferramentas.toolbus import ToolBus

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

    # Tools MCP vinculadas ao agente
    tools += tools_mcp_para_agente(agente, tenant_id=tenant_id or "")

    logger.info("Agente %s com %s tools montadas", agente.name, len(tools))
    return tools
