# TRACE: 008-alta-coesao-baixo-acoplamento | Bridge MCP via langchain-mcp-adapters. | sha256:94f669c3
"""Bridge MCP via langchain-mcp-adapters.

Conecta a servidores MCP (STDIO local, SSE remoto ou Streamable HTTP com OAuth),
lista as ferramentas expostas e as converte em tools LangChain vinculadas ao agente.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from contextlib import asynccontextmanager

from langchain_core.tools import StructuredTool
from mcp import ClientSession, StdioServerParameters
from mcp.client.sse import sse_client
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

from permissoes.filtro_saida import validar_egress
from permissoes.mcp_stdio import env_mcp_isolado, validar_comando_stdio

logger = logging.getLogger(__name__)


def _unwrap_exc(exc: Exception) -> Exception:
    """Desembrulha ExceptionGroup/TaskGroup para retornar a excecao real."""
    if isinstance(exc, BaseExceptionGroup):
        for sub in exc.exceptions:
            inner = _unwrap_exc(sub)
            if inner is not sub:
                return inner
        return exc.exceptions[0] if exc.exceptions else exc
    if exc.__cause__ and isinstance(exc.__cause__, BaseExceptionGroup):
        return _unwrap_exc(exc.__cause__)
    return exc


class McpNaoPermitido(Exception):
    """O plano do tenant nao permite MCP externo."""


class FerramentaMcpNaoEncontrada(Exception):
    """A ferramenta nao existe no servidor MCP."""


def checar_gate_plano(tenant_id: str) -> None:
    """Bloqueia a conexao se o plano do tenant explicitamente proibe MCP externo.

    Se o tenant nao possui TenantByokConfig, o acesso e permitido (default aberto).
    """
    from billing_byok.models import TenantByokConfig

    try:
        config = TenantByokConfig.objects.select_related("plan").get(tenant_id=tenant_id)
    except TenantByokConfig.DoesNotExist:
        logger.info("Tenant %s sem TenantByokConfig — permitindo MCP (default aberto).", tenant_id)
        return
    if not config.plan.allow_external_mcp:
        raise McpNaoPermitido("O plano do tenant nao permite integracao com MCP externo.")


def slugificar(nome: str) -> str:
    """Normaliza o nome do servidor para uso em nomes de ferramenta."""
    return re.sub(r"[^a-z0-9]+", "_", nome.lower()).strip("_") or "mcp"


def _parametros_stdio(connector) -> StdioServerParameters:
    """T133: valida o binário (allowlist) e isola o ambiente antes do spawn."""
    validar_comando_stdio(connector.command, connector.args or [])
    return StdioServerParameters(
        command=connector.command,
        args=connector.args or [],
        env=env_mcp_isolado(),
    )


def _montar_auth_headers(connector) -> dict[str, str]:
    """Monta headers de autenticacao para SSE e Streamable HTTP.

    Suporta:
    - OAuth via Vault (STREAMABLE_HTTP)
    - Headers customizados via user_config["custom_headers"] (SSE/HTTP)
    """
    from mcp_hub.services.credentials import credential_service

    headers = {}

    # Headers customizados do usuario (ex: x-client-id, x-client-secret)
    custom = getattr(connector, "user_config", {}) or {}
    if "custom_headers" in custom and isinstance(custom["custom_headers"], dict):
        headers.update(custom["custom_headers"])

    # OAuth para Streamable HTTP
    if connector.transport_type == "STREAMABLE_HTTP":
        headers.update(credential_service.obter_auth_headers(connector))

    return headers


@asynccontextmanager
async def _com_sessao(connector):
    """Abre uma sessao MCP inicializada (STDIO, SSE ou Streamable HTTP) como context manager."""
    if connector.transport_type == "SSE":
        validar_egress(connector.endpoint_url)
        headers = _montar_auth_headers(connector)
        async with sse_client(connector.endpoint_url, headers=headers or None) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    elif connector.transport_type == "STREAMABLE_HTTP":
        from mcp_hub.services.credentials import credential_service

        url = credential_service.resolver_endpoint_url(connector)
        validar_egress(url)
        headers = _montar_auth_headers(connector)
        async with streamablehttp_client(url, headers=headers) as (
            read,
            write,
            _,
        ):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session
    else:
        async with stdio_client(_parametros_stdio(connector)) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                yield session


async def load_tools(session: ClientSession) -> list:
    """Carrega as tools do MCP via adaptador LangChain."""
    from langchain_mcp_adapters.tools import load_mcp_tools

    return await load_mcp_tools(session)


async def _listar_async(connector) -> list:
    async with _com_sessao(connector) as session:
        return await load_tools(session)


async def _executar_async(connector, nome_ferramenta: str, argumentos: dict) -> dict:
    async with _com_sessao(connector) as session:
        ferramentas = await load_tools(session)
        for ferramenta in ferramentas:
            if ferramenta.name == nome_ferramenta:
                return await ferramenta.ainvoke(argumentos)
    raise FerramentaMcpNaoEncontrada(f"Ferramenta {nome_ferramenta} nao existe no servidor MCP.")


def listar_ferramentas(connector, *, tenant_id: str) -> list[dict]:
    """Lista as ferramentas expostas pelo servidor (para UI/teste de conexao)."""
    checar_gate_plano(tenant_id)
    inicio = time.monotonic()
    logger.info(
        "[bridge] listar_ferramentas inicio | tenant=%s connector=%s tipo=%s",
        tenant_id,
        connector.name,
        connector.transport_type,
    )
    try:
        ferramentas = asyncio.run(_listar_async(connector))
    except McpNaoPermitido:
        raise
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        real_exc = _unwrap_exc(exc)
        logger.warning(
            "[bridge] listar_ferramentas FALHA | tenant=%s connector=%s duracao=%sms erro=%s",
            tenant_id,
            connector.name,
            duracao_ms,
            real_exc,
        )
        raise real_exc from exc
    duracao_ms = int((time.monotonic() - inicio) * 1000)
    nomes = [f.nome if hasattr(f, "nome") else f.name for f in ferramentas]
    logger.info(
        "[bridge] listar_ferramentas OK | tenant=%s connector=%s duracao=%sms ferramentas=%s",
        tenant_id,
        connector.name,
        duracao_ms,
        nomes,
    )
    return [
        {
            "name": f.nome if hasattr(f, "nome") else f.name,
            "description": getattr(f, "description", "") or "",
        }
        for f in ferramentas
    ]


def _normalizar_resultado(resultado):
    """Extrai o texto/estrutura de um resultado MCP."""
    if isinstance(resultado, list):
        textos = [
            item.get("text")
            for item in resultado
            if isinstance(item, dict) and item.get("type") == "text"
        ]
        if textos:
            return "\n".join(textos)
        for item in resultado:
            if isinstance(item, dict) and item.get("structuredContent"):
                return item["structuredContent"]
    return resultado


def executar(connector, *, nome_ferramenta: str, argumentos: dict, tenant_id: str) -> dict:
    """Executa uma ferramenta MCP de forma sincrona."""
    checar_gate_plano(tenant_id)
    inicio = time.monotonic()
    logger.info(
        "[bridge] executar inicio | tenant=%s connector=%s ferramenta=%s args_keys=%s",
        tenant_id,
        connector.name,
        nome_ferramenta,
        list(argumentos.keys()),
    )
    try:
        resultado = asyncio.run(_executar_async(connector, nome_ferramenta, argumentos))
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        real_exc = _unwrap_exc(exc)
        logger.warning(
            "[bridge] executar FALHA | tenant=%s connector=%s ferramenta=%s duracao=%sms erro=%s",
            tenant_id,
            connector.name,
            nome_ferramenta,
            duracao_ms,
            real_exc,
        )
        return {"erro": str(real_exc)}
    duracao_ms = int((time.monotonic() - inicio) * 1000)
    logger.info(
        "[bridge] executar OK | tenant=%s connector=%s ferramenta=%s duracao=%sms",
        tenant_id,
        connector.name,
        nome_ferramenta,
        duracao_ms,
    )
    return {"resultado": _normalizar_resultado(resultado)}


def tools_mcp_para_agente(agente, *, tenant_id: str) -> list[StructuredTool]:
    """Converte as ferramentas MCP vinculadas ao agente em tools LangChain."""
    try:
        checar_gate_plano(tenant_id)
    except McpNaoPermitido:
        logger.info("[bridge] MCP bloqueado pelo plano do tenant %s", tenant_id)
        return []

    conectores = agente.mcp_servers.filter(is_active=True)
    tools: list[StructuredTool] = []
    for conector in conectores:
        prefixo = f"mcp_{slugificar(conector.name)}"
        try:
            ferramentas = asyncio.run(_listar_async(conector))
        except Exception as exc:  # noqa: BLE001
            real_exc = _unwrap_exc(exc)
            logger.warning(
                "[bridge] Servidor MCP %s indisponivel para agente %s: %s",
                conector.name,
                agente.name,
                real_exc,
            )
            continue
        for ferramenta in ferramentas:
            nome = f"{prefixo}__{ferramenta.name}"
            tools.append(
                StructuredTool.from_function(
                    func=lambda _c=conector, _n=ferramenta.name, _t=tenant_id, **kw: executar(
                        _c, nome_ferramenta=_n, argumentos=kw, tenant_id=_t
                    ),
                    name=nome,
                    description=(getattr(ferramenta, "description", "") or ""),
                    args_schema=getattr(ferramenta, "args_schema", None),
                )
            )
    logger.info(
        "[bridge] tools_mcp_para_agente | tenant=%s agente=%s conectores=%s tools=%s",
        tenant_id,
        agente.name,
        conectores.count(),
        len(tools),
    )
    return tools
