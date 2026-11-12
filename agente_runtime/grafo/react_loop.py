# TRACE: 008-alta-coesao-baixo-acoplamento | Orquestração ReAct: nodes, live_status, system_prompt, auditoria | sha256:25bf57ae
"""Fachada de compatibilidade: reexporta RuntimeReact e helpers do novo módulo.

O código real está em:
- runtime_react.py: RuntimeReact refatorado (GraphCache + BatchLiveStatus)
- nodes/: nodes class-based (AgenteNode, GateNode, etc.)
- graph_cache.py: GraphCache
- live_status.py: BatchLiveStatus
"""

from __future__ import annotations

from agente_runtime.grafo.runtime_react import RuntimeReact
from agente_runtime.grafo.nodes import (
    BaseNode,
    AgenteNode,
    GateNode,
    FerramentaNode,
    DecidirNode,
    AposGateNode,
)
from agente_runtime.grafo.graph_cache import GraphCache
from agente_runtime.grafo.live_status import BatchLiveStatus
from agente_runtime.grafo.react_loop_helpers import (
    EstadoReact,
    _adicionar_step,
    _salvar_live_status,
    _serializar_estado,
    _para_mensagem,
    _extrair_raciocinio,
    _extrair_prompt,
    _registrar_io,
    _registrar_io_por_id,
    _verificar_artifacto,
    _requer_aprovacao,
    _estimar_custo,
    _debitar,
    _montar_system_message,
    _recuperar_rag_se_aplicavel,
    _registrar_execucao_aprovacao,
)

__all__ = [
    "RuntimeReact",
    "EstadoReact",
    "BaseNode",
    "AgenteNode",
    "GateNode",
    "FerramentaNode",
    "DecidirNode",
    "AposGateNode",
    "GraphCache",
    "BatchLiveStatus",
    "_adicionar_step",
    "_salvar_live_status",
    "_serializar_estado",
    "_para_mensagem",
    "_extrair_raciocinio",
    "_extrair_prompt",
    "_registrar_io",
    "_registrar_io_por_id",
    "_verificar_artifacto",
    "_requer_aprovacao",
    "_estimar_custo",
    "_debitar",
    "_montar_system_message",
    "_recuperar_rag_se_aplicavel",
    "_registrar_execucao_aprovacao",
]
