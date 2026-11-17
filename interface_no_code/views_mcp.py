# TRACE: 008-alta-coesao-baixo-acoplamento | Views MCP — incluido endpoint AJAX de teste de conexao. | sha256:503c6790
"""Views MCP — incluido endpoint AJAX de teste de conexao.

Feature 003 - Motor de Agentes (Fase 6, T086).
"""

from __future__ import annotations

import json

from django.http import JsonResponse
from django.views.decorators.http import require_POST

from ferramentas.bridge_mcp import testar_conexao


@require_POST
def mcp_testar(request, connector_id: int):
    """Endpoint AJAX que testa a conexão com um servidor MCP e retorna JSON."""
    from mcp_hub.models import McpServerConnector

    try:
        connector = McpServerConnector.objects.get(id=connector_id)
    except McpServerConnector.DoesNotExist:
        return JsonResponse({"status": "erro", "erro": "Conector não encontrado"}, status=404)

    tenant_id = request.session.get("tenant_id", "")
    resultado = testar_conexao(connector, tenant_id=tenant_id)
    return JsonResponse(resultado)


__all__ = ["mcp_testar"]
