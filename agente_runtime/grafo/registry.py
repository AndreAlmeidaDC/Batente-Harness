# TRACE: 008-alta-coesao-baixo-acoplamento | Registry de blueprints | sha256:dc771139
"""Registry de blueprints do runtime (modos de execução).

Mapeia o nome do kit (``react_loop``, ``runtime``, etc.) para a classe de
runtime que executa as sessões do agente. Um agente no modo ``executor``
usa o mesmo blueprint, mas as sessões são criadas como "sessões de
sistema" (sem humano), disparadas por agendamento.
"""

import logging

logger = logging.getLogger(__name__)


class BlueprintDesconhecido(KeyError):
    """Exceção para blueprint não registrado."""


class RegistryDeBlueprints:
    """Registro nome → construtor de runtime."""

    def __init__(self):
        self._construtores: dict[str, type] = {}

    def registrar(self, nome: str, construtor) -> None:
        """Registra um construtor de runtime sob um nome de blueprint."""
        if not nome:
            raise ValueError("Nome de blueprint não pode ser vazio.")
        self._construtores[nome] = construtor
        logger.debug("Blueprint '%s' registrado.", nome)

    def obter(self, nome: str):
        """Retorna o construtor do blueprint (ou lança BlueprintDesconhecido)."""
        try:
            return self._construtores[nome]
        except KeyError as exc:
            raise BlueprintDesconhecido(nome) from exc

    def listar(self) -> list[str]:
        """Lista os nomes de blueprints registrados."""
        return sorted(self._construtores)

    def construir(self, template):
        """Instancia o runtime do blueprint do agente (padrão ``react_loop``)."""
        nome = (template.blueprint or "react_loop").strip() or "react_loop"
        try:
            construtor = self.obter(nome)
        except BlueprintDesconhecido:
            logger.warning("Blueprint '%s' não registrado; usando react_loop.", nome)
            construtor = RuntimeReact
        return construtor()


registry = RegistryDeBlueprints()

from agente_runtime.grafo.react_loop import RuntimeReact  # noqa: E402

registry.registrar("react_loop", RuntimeReact)

__all__ = [
    "BlueprintDesconhecido",
    "RegistryDeBlueprints",
    "registry",
    "RuntimeReact",
]
