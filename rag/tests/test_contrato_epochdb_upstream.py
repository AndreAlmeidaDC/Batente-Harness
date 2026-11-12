# TRACE: 008-alta-coesao-baixo-acoplamento | Contrato mínimo exigido do EpochDB pelo backend do Harness. | sha256:b8ed1cd0
"""Contrato mínimo exigido do EpochDB pelo backend do Harness."""

import inspect

import pytest


def test_epochdb_expoe_api_publica_necessaria_ao_rag():
    """Verifica as operações públicas usadas pelo adaptador do RAG."""
    from epochdb import EpochDB

    parametros = inspect.signature(EpochDB).parameters
    assert {"storage_dir", "embedding_model", "dim", "tenant", "auto_extract"} <= set(parametros)

    operacoes = ("remember", "remember_batch", "query", "multi_hop", "delete", "stats", "close")
    assert all(callable(getattr(EpochDB, nome, None)) for nome in operacoes)


def test_epochdb_lote_recebe_itens_estruturados():
    """Garante que o adapter envie lote no formato da API upstream atual."""
    from epochdb import EpochDB

    parametros = inspect.signature(EpochDB.remember_batch).parameters
    assert "items" in parametros


def test_handle_route_do_upstream_e_reaproveitavel_sem_socket():
    """O wrapper multi-tenant reaproveita o roteamento do upstream (T011).

    ``_Despachante`` (``servidor_multitenant``) instancia o handler sem
    socket e delega a ``handle_route``; rota desconhecida precisa continuar
    virando ``ValueError`` para o wrapper mapear em 404.
    """
    from epochdb.api.server import EpochDBRequestHandler

    despachante = EpochDBRequestHandler.__new__(EpochDBRequestHandler)
    despachante.db = None
    assert callable(despachante.handle_route)

    with pytest.raises(ValueError, match="Unknown route"):
        despachante.handle_route("/rota-que-nao-existe", {})
