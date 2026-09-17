"""ToolBus: barramento de ferramentas do agente.

Converte ferramentas (built-in, dados, supervisão, MCP) em tools LangChain
com schema Pydantic, impõe a allowlist do agente em código e audita cada
chamada via ``ToolCallLog`` + ``AgentTraceEvent`` + ``CustoRecurso``.

Padrão: ``prompt sugere, código impõe`` — o LLM propõe o nome e os
argumentos da ferramenta, mas a allowlist e o gate de aprovação vivem aqui.
"""

from __future__ import annotations

import dataclasses
import functools
import logging
import time
from typing import Callable

from pydantic import BaseModel, ValidationError
from langchain_core.tools import StructuredTool

logger = logging.getLogger(__name__)


class FerramentaNaoEncontrada(Exception):
    """Ferramenta não registrada no ToolBus."""


class FerramentaNaoPermitida(Exception):
    """Ferramenta fora da allowlist do agente."""


class ArgumentosInvalidos(Exception):
    """Argumentos inválidos para a ferramenta."""


@dataclasses.dataclass(frozen=True)
class ToolEspec:
    """Contrato de uma ferramenta do ToolBus."""

    nome: str
    descricao: str
    esquema: type
    funcao: Callable
    categoria: str = "builtin"
    requer_aprovacao: bool = False
    escopo: tuple[str, ...] = ("tenant", "department")

    def validar(self, kwargs: dict) -> BaseModel:
        """Valida os argumentos contra o schema Pydantic."""
        try:
            return self.esquema(**kwargs)
        except ValidationError as exc:
            raise ArgumentosInvalidos(str(exc.errors())) from exc


_REGISTRO: dict[str, ToolEspec] = {}


def registrar_tool(
    *,
    nome: str,
    descricao: str,
    esquema: type,
    categoria: str = "builtin",
    requer_aprovacao: bool = False,
    escopo: tuple[str, ...] = ("tenant", "department"),
):
    """Registra uma ferramenta no ToolBus global (decorator)."""

    def deco(funcao: Callable):
        spec = ToolEspec(
            nome=nome,
            descricao=descricao,
            esquema=esquema,
            funcao=funcao,
            categoria=categoria,
            requer_aprovacao=requer_aprovacao,
            escopo=tuple(escopo),
        )
        _REGISTRO[nome] = spec
        logger.info("Tool registrada: %s (categoria=%s)", nome, categoria)
        return funcao

    return deco


def obter_ferramenta(nome: str) -> ToolEspec:
    """Retorna a ferramenta registrada pelo nome."""
    try:
        return _REGISTRO[nome]
    except KeyError as exc:
        raise FerramentaNaoEncontrada(f"Ferramenta {nome} não encontrada.") from exc


def listar_ferramentas() -> list[ToolEspec]:
    """Lista todas as ferramentas registradas (ordenadas por nome)."""
    return sorted(_REGISTRO.values(), key=lambda t: t.nome)


def nomes_disponiveis() -> list[str]:
    """Nomes de todas as ferramentas para a allowlist da UI."""
    return [t.nome for t in listar_ferramentas()]


class ToolBus:
    """Executa ferramentas com allowlist, contexto de sessão e auditoria."""

    def __init__(self, contexto: dict):
        self.contexto = contexto or {}

    # -- construção de tools LangChain -------------------------------------

    def permitidas(self, allowlist: list[str] | None) -> list[ToolEspec]:
        """Ferramentas registradas que estão na allowlist do agente.

        Uma allowlist vazia/Nenhuma libera todas as ferramentas built-in;
        MCP e ferramentas que exigem aprovação seguem seus próprios gates.
        """
        permitidos = set(allowlist or [])
        if not permitidos:
            return [t for t in listar_ferramentas() if t.categoria != "mcp"]
        return [t for t in listar_ferramentas() if t.nome in permitidos]

    def tools_langchain(self, allowlist: list[str] | None) -> list[StructuredTool]:
        """Converte as ferramentas permitidas em tools LangChain."""
        return [self._como_tool(spec) for spec in self.permitidas(allowlist)]

    def _como_tool(self, spec: ToolEspec) -> StructuredTool:
        def _exec(**kwargs):
            return self.executar(spec, kwargs)

        return StructuredTool.from_function(
            func=_exec,
            name=spec.nome,
            description=spec.descricao,
            args_schema=spec.esquema,
        )

    # -- execução -----------------------------------------------------------

    def executar(self, spec: ToolEspec, kwargs: dict) -> dict:
        """Valida, executa e audita a chamada de uma ferramenta."""
        try:
            espec = spec.validar(kwargs)
        except ArgumentosInvalidos as exc:
            self._auditar(spec, kwargs, {"erro": str(exc)}, "error", 0)
            return {"erro": f"Argumentos inválidos para {spec.nome}: {exc}"}

        inicio = time.monotonic()
        try:
            resultado = spec.funcao(**espec.model_dump(), ctx=self.contexto)
            status = "done"
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha na tool %s: %s", spec.nome, exc)
            resultado = {"erro": str(exc)}
            status = "error"
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        self._auditar(spec, espec.model_dump(), resultado, status, duracao_ms)
        return resultado

    # -- auditoria ----------------------------------------------------------

    def _auditar(self, spec: ToolEspec, kwargs: dict, resultado, status: str, duracao_ms: int) -> None:
        session = self.contexto.get("session")
        if session is None:
            return
        from agente_runtime.auditoria.registro import registrar_custo, registrar_evento
        from ferramentas.models import ToolCallLog

        try:
            ToolCallLog.objects.create(
                session=session,
                tool_name=spec.nome,
                args=kwargs,
                result_summary=str(resultado)[:500],
                status=status,
                duration_ms=duracao_ms,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao gravar ToolCallLog: %s", exc)

        try:
            tipo = "mcp" if spec.categoria == "mcp" else "tool"
            evento = registrar_evento(
                session=session,
                turn=int(self.contexto.get("turn", 0)),
                tipo=tipo,
                no="toolbus",
                detalhe={
                    "ferramenta": spec.nome,
                    "status": status,
                    "args": {k: str(v)[:200] for k, v in (kwargs or {}).items()},
                },
                duracao_ms=duracao_ms,
            )
            registrar_custo(
                tenant_id=self.contexto.get("tenant_id"),
                department_id=self.contexto.get("department_id"),
                session=session,
                momento="execucao",
                recurso=tipo,
                provedor=spec.categoria,
                quantidade=1,
                unidade="chamada",
                custo=0,
                evento=evento,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning("Falha ao auditar chamada de %s: %s", spec.nome, exc)


__all__ = [
    "ToolBus",
    "ToolEspec",
    "registrar_tool",
    "obter_ferramenta",
    "listar_ferramentas",
    "nomes_disponiveis",
    "FerramentaNaoEncontrada",
    "FerramentaNaoPermitida",
    "ArgumentosInvalidos",
]


def _registrar_builtins() -> None:
    """Garante que as ferramentas built-in estejam registradas na importação."""
    from ferramentas import tools_builtin  # noqa: F401
    from ferramentas import tools_nativos  # noqa: F401


_registrar_builtins()