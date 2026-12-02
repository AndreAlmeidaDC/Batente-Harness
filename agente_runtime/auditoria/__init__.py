# TRACE: 008-alta-coesao-baixo-acoplamento | Event store e medição de custo da execução de agentes. | sha256:871a4e53
"""Event store e medição de custo da execução de agentes."""

from agente_runtime.auditoria.registro import (
    registrar_custo,
    registrar_evento,
)

__all__ = ["registrar_evento", "registrar_custo"]
