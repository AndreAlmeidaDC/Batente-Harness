# TRACE: 008-alta-coesao-baixo-acoplamento | REST tools dinâmicas | sha256:6baf3849
"""Ponte entre RestToolConfig (CRUD) e ToolBus (runtime).

Converte tools REST configuradas via UI em ToolEspec executaveis pelo agente.
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from pydantic import BaseModel, Field

from ferramentas.toolbus import ToolEspec, classificar_risco
from permissoes.filtro_saida import SaidaBloqueada, requisicao_egress

logger = logging.getLogger(__name__)


class RestToolSchema(BaseModel):
    """Schema generico para tools REST."""

    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Parametros da requisicao (query params para GET, body para POST)",
    )


def _executar_rest(
    url: str,
    method: str,
    headers: dict,
    body_template: str,
    auth_type: str,
    auth_header: str,
    auth_prefix: str,
    response_mapping: str,
    requires_approval: bool,
    ctx: dict | None = None,
    **kwargs,
) -> dict:
    """Funcao executora genérica para tools REST."""
    params = kwargs.get("params", {})
    requisicao_headers = dict(headers)

    # Injetar API key do contexto se necessario
    if auth_type != "none" and ctx:
        api_key = ctx.get("api_key") or ctx.get(f"{auth_type}_key")
        if api_key and auth_header:
            valor = f"{auth_prefix} {api_key}".strip() if auth_prefix else api_key
            requisicao_headers[auth_header] = valor

    # Montar body
    body = None
    if method in ("POST", "PUT", "PATCH") and body_template:
        try:
            body = json.loads(body_template)
            # Substituir placeholders {param} pelo valor dos params
            for k, v in params.items():
                if isinstance(v, str):
                    body_str = json.dumps(body).replace(f"{{{k}}}", v)
                    body = json.loads(body_str)
        except (json.JSONDecodeError, TypeError):
            body = params

    try:
        resp = requisicao_egress(
            method,
            url,
            headers=requisicao_headers,
            params=params if method == "GET" else None,
            json=body if method in ("POST", "PUT", "PATCH") else None,
            timeout=30,
        )

        resultado = {
            "status": resp.status_code,
            "url": url,
        }

        # Tentar parsear JSON
        try:
            dados = resp.json()
        except Exception:
            dados = resp.text[:2000]

        # Aplicar response_mapping (JSONPath basico)
        if response_mapping and isinstance(dados, dict):
            for parte in response_mapping.split("."):
                if isinstance(dados, dict):
                    dados = dados.get(parte, dados)

        resultado["data"] = dados
        return resultado

    except SaidaBloqueada as exc:
        return {"erro": f"Bloqueado pelo filtro de egress: {exc}", "status": 403}
    except httpx.TimeoutException:
        return {"erro": f"Timeout ao chamar {url}", "status": 504}
    except httpx.RequestError as exc:
        return {"erro": f"Erro de conexao: {exc}", "status": 500}


def carregar_rest_tools(tenant_id) -> list[ToolEspec]:
    """Carrega tools REST do tenant como ToolEspec.

    Returns:
        Lista de ToolEspec prontas para o ToolBus.
    """
    from ferramentas.models import RestToolConfig

    tools = []
    try:
        configs = RestToolConfig.objects.filter(tenant_id=tenant_id, is_active=True)
    except Exception:
        return tools

    for config in configs:
        nome = f"rest_{config.nome.lower().replace(' ', '_').replace('-', '_')}"

        # Funcao parcial com os parametros da config
        def _make_exec(c):
            def _exec(ctx=None, **kwargs):
                return _executar_rest(
                    url=c.url,
                    method=c.method,
                    headers=c.headers or {},
                    body_template=c.body_template or "",
                    auth_type=c.auth_type,
                    auth_header=c.auth_header,
                    auth_prefix=c.auth_prefix,
                    response_mapping=c.response_mapping,
                    requires_approval=c.requer_aprovacao,
                    ctx=ctx or {},
                    **kwargs,
                )

            return _exec

        spec = ToolEspec(
            nome=nome,
            descricao=config.descricao or f"Tool REST: {config.method} {config.nome}",
            esquema=RestToolSchema,
            funcao=_make_exec(config),
            categoria="rest",
            requer_aprovacao=config.requer_aprovacao,
            escopo=("tenant",),
            risco=classificar_risco("rest", config.requer_aprovacao),
        )
        tools.append(spec)

    return tools
