# TRACE: 008-alta-coesao-baixo-acoplamento | Testes unitários de EpochAdapter: remember, search com scope. | sha256:29e97696
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes unitários de EpochAdapter com scope. | sha256:pendente
"""Testes unitários de EpochAdapter: remember, search com scope."""

from __future__ import annotations

from unittest.mock import MagicMock, patch


class TestEpochAdapter:
    """Testes do adaptador EpochDB."""

    def test_remember_injeta_escopo(self):
        """remember injeta tenant_id e rag_namespace nos metadados."""
        from memoria_agentica.services.epoch_adapter import EpochAdapter

        with patch("memoria_agentica.services.epoch_adapter.EpochDB") as mock_db:
            mock_instance = MagicMock()
            mock_instance.remember.return_value = "atom_123"
            mock_db.return_value = mock_instance

            adapter = EpochAdapter(
                tenant_id="tenant_x",
                namespace="sessao:agente:sessao",
            )
            adapter.remember(
                content="texto de teste",
                memory_type="semantic_note",
                metadata={"chave": "valor"},
            )

            # Verifica que remember foi chamado com metadados contendo escopo
            call_kwargs = mock_instance.remember.call_args.kwargs
            metadados = call_kwargs["metadata"]
            assert metadados["tenant_id"] == "tenant_x"
            assert metadados["rag_namespace"] == "sessao:agente:sessao"
            assert metadados["chave"] == "valor"

    def test_search_injeta_filtros_escopo(self):
        """search injeta tenant_id e rag_namespace nos filtros."""
        from memoria_agentica.services.epoch_adapter import EpochAdapter

        with patch("memoria_agentica.services.epoch_adapter.EpochDB") as mock_db:
            mock_instance = MagicMock()
            mock_instance.query.return_value = []
            mock_db.return_value = mock_instance

            adapter = EpochAdapter(
                tenant_id="tenant_y",
                namespace="agente:agente_z",
            )
            adapter.search(
                query="consulta teste",
                memory_type="semantic_note",
                limite=5,
                filtros={"filtro_custom": "valor"},
            )

            call_kwargs = mock_instance.query.call_args.kwargs
            filtros = call_kwargs["filters"]
            assert filtros["tenant_id"] == "tenant_y"
            assert filtros["rag_namespace"] == "agente:agente_z"
            assert filtros["filtro_custom"] == "valor"
            assert filtros["memory_type"] == "semantic_note"
