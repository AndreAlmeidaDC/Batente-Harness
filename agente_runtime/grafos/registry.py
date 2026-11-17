# TRACE: 008-alta-coesao-baixo-acoplamento | Registry de blueprints (stub). | sha256:cd8e7bcb
"""Registry de blueprints (stub).

Resolve `AgentSpec.blueprint` para grafo compilado.
Feature 003 - Motor de Agentes (Fase 1, T013).
"""

from __future__ import annotations

from typing import Any


class BlueprintRegistry:
    """Registry de blueprints disponíveis."""

    def __init__(self) -> None:
        self._blueprints: dict[str, Any] = {}

    def registrar(self, nome: str, blueprint: Any) -> None:
        """Registra um blueprint pelo nome."""
        self._blueprints[nome] = blueprint

    def resolver(self, nome: str) -> Any:
        """Resolve um blueprint pelo nome."""
        return self._blueprints.get(nome)


_registry = BlueprintRegistry()


def obter_registry() -> BlueprintRegistry:
    """Retorna o registry global de blueprints."""
    return _registry


__all__ = ["BlueprintRegistry", "obter_registry"]
