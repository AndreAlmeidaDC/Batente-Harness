# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do contrato BackendRAG e dos erros de transporte da fachada. | sha256:e99ef08c
"""Testes do contrato BackendRAG e dos erros de transporte da fachada."""

from rag.contracts import (
    BackendRAG,
    ServidorIndisponivel,
    TenantDesconhecido,
    ValidacaoEpochDB,
)
from rag.erros import RagErro
from rag.services.backend_epochdb import RepositorioRagEpochDB
from rag.services.cliente_epochdb import RemoteEpochDB


class _BancoFalso:
    """Instância EpochDB mínima só para montar o repositório."""

    def __init__(self, **_kwargs) -> None:
        pass

    def close(self) -> None:
        pass


def _repositorio(diretorio) -> RepositorioRagEpochDB:
    return RepositorioRagEpochDB(
        diretorio=str(diretorio),
        tenant_id="11111111-1111-1111-1111-111111111111",
        namespace="sessao-a",
        modelo_embedding="modelo-local-v1",
        dimensao=3,
        fingerprint="modelo-local-v1",
        url_embedder="http://app/internal/embed/",
        fabrica_epochdb=_BancoFalso,
    )


def test_repositorio_embarcado_satisfaz_backendrag(tmp_path):
    repositorio = _repositorio(tmp_path)
    try:
        assert isinstance(repositorio, BackendRAG)
    finally:
        repositorio.fechar()


def test_cliente_remoto_satisfaz_backendrag():
    """Os dois modos (embarcado/remoto) satisfazem o mesmo contrato."""
    cliente = RemoteEpochDB(
        url="http://epochdb:8080",
        tenant_id="11111111-1111-1111-1111-111111111111",
        namespace="sessao-a",
    )
    try:
        assert isinstance(cliente, BackendRAG)
    finally:
        cliente.fechar()


def test_excecoes_de_transporte_compartilham_a_base_do_rag():
    for classe in (ServidorIndisponivel, TenantDesconhecido, ValidacaoEpochDB):
        assert issubclass(classe, RagErro)
        assert str(classe("detalhe"))  # mensagem acionável em pt-BR


def test_tenant_desconhecido_identifica_o_tenant_recusado():
    erro = TenantDesconhecido("99999999-9999-9999-9999-999999999999")
    assert "99999999-9999-9999-9999-999999999999" in str(erro)
    assert "nao autorizado" in str(erro)
