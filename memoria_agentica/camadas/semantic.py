# TRACE: 008-alta-coesao-baixo-acoplamento | Semantic Memory (Camada 3) — notas, fatos, regras, correções. | sha256:d5e3cabd
# TRACE: 008-alta-coesao-baixo-acoplamento | Semantic Memory (Camada 3). | sha256:pendente
"""Semantic Memory (Camada 3) — notas, fatos, regras, correções."""

from __future__ import annotations

from typing import Any

from ..services.fachada import MemoriaService


class SemanticMemory:
    """Camada Semântica — armazena notas, fatos, regras, correções."""

    def __init__(self, contexto: dict):
        self._servico = MemoriaService(contexto)

    def armazenar_nota(self, *, nota: dict) -> None:
        """Armazena nota semântica + KG triples."""
        self._servico.armazenar_nota(nota=nota)

    def recuperar(
        self,
        *,
        query: str,
        limite: int = 5,
    ) -> list[Any]:
        """Recupera notas relevantes (RRF + KG expansion)."""
        return self._servico.recuperar_memorias(query=query, limite=limite)

    def consolidar(self, *, notas_ids: list[str], conteudo: str) -> None:
        """Merge de notas similares."""
        # Implementação via adapter (update + delete hard)
        pass

    def expirar(self, *, nota_id: str) -> None:
        """Marca nota como expirada."""
        # Implementação via adapter (update com _deleted)
        pass

    def superseder(
        self,
        *,
        old_id: str,
        new_nota: dict,
    ) -> None:
        """Supersede fato antigo."""
        from ..services.epoch_adapter import EpochAdapter

        contexto = self._servico.contexto
        adapter = EpochAdapter(
            tenant_id=contexto.get("tenant_id", ""),
            namespace=f"{contexto.get('nivel', 'tenant')}:{contexto.get('agente_id', '')}",
        )
        adapter.supersede(
            old_id=old_id,
            new_content=new_nota.get("conteudo", ""),
            memory_type=new_nota.get("tipo", "semantic_note"),
            metadata=new_nota.get("metadados", {}),
        )
