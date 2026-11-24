# TRACE: 008-alta-coesao-baixo-acoplamento | Conector MCP: integra o barramento de ferramentas a servidores MCP. | sha256:799157aa
"""Conector MCP: integra o barramento de ferramentas a servidores MCP.

Suporta transporte STDIO (processo local), SSE (HTTP remoto) e
Streamable HTTP (HTTP remoto com OAuth 2.0). O gating por plano
e feito antes de conectar: tenants sem permissao de MCP externo
sao bloqueados.
"""

import asyncio
import logging

from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

from permissoes.mcp_stdio import env_mcp_isolado, validar_comando_stdio

logger = logging.getLogger(__name__)


class McpNaoPermitido(Exception):
    """O plano do tenant nao permite MCP externo."""


class ConectorMcp:
    """Conecta e lista ferramentas de um servidor MCP."""

    def __init__(self, connector):
        self.connector = connector

    def _checar_gate(self, tenant_id):
        """Bloqueia a conexao se o plano explicitamente proibe MCP externo.

        Se o tenant nao possui TenantByokConfig, o acesso e permitido (default aberto).
        """
        from billing_byok.models import TenantByokConfig

        try:
            config = TenantByokConfig.objects.select_related("plan").get(tenant_id=tenant_id)
        except TenantByokConfig.DoesNotExist:
            logger.info(
                "Tenant %s sem TenantByokConfig — permitindo MCP (default aberto).", tenant_id
            )
            return
        if not config.plan.allow_external_mcp:
            raise McpNaoPermitido("O plano do tenant nao permite integracao com MCP externo.")

    def _parametros(self):
        if self.connector.transport_type == "STDIO":
            validar_comando_stdio(self.connector.command, self.connector.args or [])
            return StdioServerParameters(
                command=self.connector.command,
                args=self.connector.args or [],
                env=env_mcp_isolado(),
            )
        return None

    def _auth_headers(self):
        """Monta headers OAuth para Streamable HTTP."""
        from mcp_hub.services.credentials import credential_service

        if self.connector.transport_type != "STREAMABLE_HTTP":
            return {}
        return credential_service.obter_auth_headers(self.connector)

    async def _listar_async(self, tenant_id):
        self._checar_gate(tenant_id)
        if self.connector.transport_type == "SSE":
            async with sse_client(self.connector.endpoint_url) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await session.list_tools()
        if self.connector.transport_type == "STREAMABLE_HTTP":
            from mcp_hub.services.credentials import credential_service

            url = credential_service.resolver_endpoint_url(self.connector)
            headers = self._auth_headers()
            async with streamablehttp_client(url, headers=headers) as (
                read,
                write,
                _,
            ):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    return await session.list_tools()
        async with stdio_client(self._parametros()) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return await session.list_tools()

    def listar_ferramentas(self, tenant_id):
        """Lista as ferramentas expostas pelo servidor MCP."""
        try:
            return asyncio.run(self._listar_async(tenant_id))
        except Exception as exc:
            logger.warning("Falha ao conectar em %s: %s", self.connector.name, exc)
            raise
