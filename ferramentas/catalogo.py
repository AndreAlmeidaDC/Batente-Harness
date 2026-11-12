# TRACE: 008-alta-coesao-baixo-acoplamento | Catálogo único de ferramentas (T130): built-in, REST, MCP e plugins. | sha256:9be60434
"""Catálogo único de ferramentas (T130): built-in, REST, MCP e plugins.

Toda ferramenta — de qualquer fonte — é descrita por **schema, categoria,
risco e escopo** em um único ponto (:func:`catalogo_agente`). O catálogo é
somente leitura: a construção executável continua com o ``ToolBus``
(built-in/REST/plugins) e o ``bridge_mcp`` (MCP).

Consumidores:
  - system message do agente (``_montar_system_message``);
  - allowlist e gate de aprovação de todas as fontes (T131).
"""

from __future__ import annotations

import dataclasses
import logging

from ferramentas.toolbus import ToolEspec, classificar_risco, listar_ferramentas

logger = logging.getLogger(__name__)

FONTES: tuple[str, ...] = ("builtin", "rest", "mcp", "plugin")


@dataclasses.dataclass(frozen=True)
class ItemCatalogo:
    """Descrição uniforme de uma ferramenta, independente da fonte."""

    nome: str
    descricao: str
    esquema: type | None
    categoria: str
    risco: str
    escopo: tuple[str, ...]
    fonte: str
    requer_aprovacao: bool = False

    def completos(self) -> bool:
        """True se os quatro atributos obrigatórios (T130) estão preenchidos."""
        return bool(
            self.nome and self.esquema is not None and self.categoria and self.risco and self.escopo
        )


def _item_de_spec(spec: ToolEspec, fonte: str) -> ItemCatalogo:
    """Converte um ``ToolEspec`` em item do catálogo."""
    return ItemCatalogo(
        nome=spec.nome,
        descricao=spec.descricao,
        esquema=spec.esquema,
        categoria=spec.categoria,
        risco=spec.risco,
        escopo=tuple(spec.escopo),
        fonte=fonte,
        requer_aprovacao=spec.requer_aprovacao,
    )


def _ids_do_agente(agente, contexto: dict | None = None) -> tuple[str | None, str | None]:
    """Extrai tenant/department do contexto ou deriva do department do agente."""
    contexto = contexto or {}
    tenant_id = contexto.get("tenant_id")
    department_id = contexto.get("department_id")
    if not tenant_id or not department_id:
        dept = getattr(agente, "department", None)
        if dept is not None:
            tenant_id = tenant_id or str(dept.tenant_id)
            department_id = department_id or str(dept.id)
    return tenant_id, department_id


def specs_plugins(agente, contexto: dict | None = None) -> list[ToolEspec]:
    """ToolEspec das tools de plugins ativos — fonte única para ``montar_tools``.

    Args:
        agente: ``AgentTemplate`` (usado como fallback de tenant/department).
        contexto: dict com ``tenant_id``/``department_id``.

    Returns:
        Specs com schema, categoria, risco e escopo preenchidos.
    """
    tenant_id, department_id = _ids_do_agente(agente, contexto)
    try:
        from plugin.services.plugin_loader import plugin_tool_loader

        specs_dict = plugin_tool_loader.get_plugin_tools(tenant_id, department_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Erro ao carregar plugin tools: %s", exc)
        return []

    especs: list[ToolEspec] = []
    for spec_dict in specs_dict or []:
        try:
            categoria = spec_dict.get("categoria", "plugin")
            requer = bool(spec_dict.get("requer_aprovacao", False))
            especs.append(
                ToolEspec(
                    nome=spec_dict["nome"],
                    descricao=spec_dict["descricao"],
                    esquema=spec_dict["esquema"],
                    funcao=spec_dict["funcao"],
                    categoria=categoria,
                    requer_aprovacao=requer,
                    escopo=("tenant", "department"),
                    risco=classificar_risco(categoria, requer),
                )
            )
            logger.debug(
                "Plugin tool catalogada: %s (plugin=%s)",
                spec_dict["nome"],
                spec_dict.get("plugin_name"),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Erro ao catalogar plugin tool %s: %s", spec_dict.get("nome"), exc)
    return especs


def catalogo_agente(
    agente,
    contexto: dict | None = None,
    *,
    incluir_mcp: bool = False,
) -> list[ItemCatalogo]:
    """Catálogo único das ferramentas do agente (T130).

    Compõe as quatro fontes sem aplicar allowlist (filtro é responsabilidade
    do consumidor — T131).

    Args:
        agente: ``AgentTemplate``.
        contexto: dict com ``tenant_id``/``department_id`` (fallback: department).
        incluir_mcp: conecta aos servidores MCP para listar as tools (custo de
            I/O — use só quando a conexão já é necessária).

    Returns:
        Itens ordenados por (fonte, nome), cada um com schema, categoria,
        risco e escopo.
    """
    tenant_id, department_id = _ids_do_agente(agente, contexto)

    itens = [_item_de_spec(spec, "builtin") for spec in listar_ferramentas()]

    if tenant_id:
        from ferramentas.rest_bridge import carregar_rest_tools

        try:
            itens += [_item_de_spec(spec, "rest") for spec in carregar_rest_tools(tenant_id)]
        except Exception as exc:  # noqa: BLE001
            logger.warning("Erro ao catalogar REST tools: %s", exc)

    itens += [_item_de_spec(spec, "plugin") for spec in specs_plugins(agente, contexto)]

    if incluir_mcp and tenant_id:
        itens += _itens_mcp(agente, tenant_id)

    return sorted(itens, key=lambda item: (item.fonte, item.nome))


def _itens_mcp(agente, tenant_id: str) -> list[ItemCatalogo]:
    """Itens do catálogo para as tools MCP vinculadas ao agente."""
    from ferramentas.bridge_mcp import tools_mcp_para_agente

    try:
        tools = tools_mcp_para_agente(agente, tenant_id=tenant_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Erro ao catalogar tools MCP: %s", exc)
        return []

    return [
        ItemCatalogo(
            nome=tool.name,
            descricao=tool.description or "",
            esquema=getattr(tool, "args_schema", None),
            categoria="mcp",
            risco=classificar_risco("mcp", False),
            escopo=("tenant", "department"),
            fonte="mcp",
        )
        for tool in tools
    ]


__all__ = [
    "FONTES",
    "ItemCatalogo",
    "catalogo_agente",
    "specs_plugins",
]
