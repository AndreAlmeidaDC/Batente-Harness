# TRACE: 008-alta-coesao-baixo-acoplamento | `BaseNode` — `__slots__`, `weakref`, `__call__` abstrato | sha256:bea10e88
"""Base class para nodes do grafo ReAct.

Elimina closures, permite cache de instâncias, testabilidade isolada.
"""

from __future__ import annotations

import weakref
from abc import ABC, abstractmethod
from typing import Any

from langchain_core.tools import StructuredTool

from agente_runtime.grafo.react_loop_helpers import EstadoReact


class BaseNode(ABC):
    """Node base do grafo ReAct.

    Atributos:
        tools: Lista de tools LangChain vinculadas ao agente.
        runtime_ref: Weak reference ao RuntimeReact (evita ciclos).
    """

    __slots__ = ("tools", "runtime_ref")

    def __init__(self, tools: list[StructuredTool], runtime_ref: weakref.ref):
        self.tools = tools
        self.runtime_ref = runtime_ref

    @abstractmethod
    def __call__(self, estado: EstadoReact) -> dict[str, Any]:
        """Executa o node. Deve retornar dict com chaves para merge no estado."""
        pass

    def _get_runtime(self):
        """Retorna o RuntimeReact ou None se foi garbage collected."""
        return self.runtime_ref() if self.runtime_ref else None
