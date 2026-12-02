# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do purge por tenant (M07/LGPD): remove só o tenant alvo, idempotente. | sha256:36b90784
"""Testes do purge por tenant (M07/LGPD): remove só o tenant alvo, idempotente."""

from __future__ import annotations

import json
import uuid

import pytest

from multi_tenant.models import Tenant
from rag.services.servidor_multitenant import (
    ROTA_PURGE,
    EpochDBMultiTenantServer,
    RegistroEpochDB,
)

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"
TENANT_FORA = "44444444-4444-4444-4444-444444444444"
DIMENSAO = 4

pytestmark = pytest.mark.django_db


class EmbedderFalso:
    """Vetor unitário constante: isolamento fica por conta do filtro."""

    def __init__(self, dimensao: int = DIMENSAO) -> None:
        self._dimensao = dimensao

    def encode(self, textos, is_query: bool | None = None, normalize_embeddings=True):
        if isinstance(textos, str):
            return self._vetor()
        return [self._vetor() for _ in textos]

    def encode_batch(self, textos, is_query: bool | None = None):
        return self.encode(textos, is_query=is_query)

    def close(self) -> None:
        return None

    def _vetor(self):
        vetor = [0.0] * self._dimensao
        vetor[0] = 1.0
        return vetor


def _criar_tenant(tenant_id: str) -> Tenant:
    return Tenant.objects.create(id=uuid.UUID(tenant_id), name=f"Tenant {tenant_id}")


def _enviar(servidor, rota, corpo, *, tenant: str | None = None, headers=None):
    cabecalhos = dict(headers or {})
    if tenant is not None:
        cabecalhos["X-Tenant"] = tenant
    return servidor.processar("POST", rota, cabecalhos, json.dumps(corpo))


def _memorizar(servidor, tenant_id: str, texto: str) -> None:
    status, _ = _enviar(
        servidor,
        "/remember",
        {"text": texto, "metadata": {"tenant_id": tenant_id, "rag_namespace": "sessao:x"}},
        tenant=tenant_id,
    )
    assert status == 200


def _consultar(servidor, tenant_id: str) -> list[dict]:
    status, dados = _enviar(
        servidor,
        "/query",
        {"text": "segredo", "k": 10, "filters": {"tenant_id": tenant_id}},
        tenant=tenant_id,
    )
    assert status == 200
    return dados["memories"]


@pytest.fixture
def contexto(tmp_path):
    registro = RegistroEpochDB(
        diretorio_base=tmp_path,
        modelo_embedding="modelo-teste",
        dimensao=DIMENSAO,
        fabrica_embedder=lambda tenant_id: EmbedderFalso(),
    )
    servidor = EpochDBMultiTenantServer(registro=registro)
    _criar_tenant(TENANT_A)
    _criar_tenant(TENANT_B)
    try:
        yield registro, servidor, tmp_path
    finally:
        registro.fechar_tudo()


def test_purge_remove_apenas_o_tenant_alvo(contexto):
    _registro, servidor, diretorio = contexto
    _memorizar(servidor, TENANT_A, "segredo da A")
    _memorizar(servidor, TENANT_B, "segredo da B")

    status, dados = _enviar(servidor, ROTA_PURGE, {"tenant": TENANT_A, "hard": True})

    assert (status, dados) == (200, {"status": "purga_ok"})
    assert not (diretorio / "tenants" / TENANT_A).exists()
    assert (diretorio / "tenants" / TENANT_B).exists()
    assert [memoria["payload"] for memoria in _consultar(servidor, TENANT_B)] == ["segredo da B"]


def test_purge_e_idempotente(contexto):
    _registro, servidor, _diretorio = contexto
    _memorizar(servidor, TENANT_A, "segredo da A")

    primeira = _enviar(servidor, ROTA_PURGE, {"tenant": TENANT_A, "hard": True})
    segunda = _enviar(servidor, ROTA_PURGE, {"tenant": TENANT_A, "hard": True})

    assert primeira == segunda == (200, {"status": "purga_ok"})


def test_purge_zera_os_dados_do_tenant_alvo(contexto):
    _registro, servidor, _diretorio = contexto
    _memorizar(servidor, TENANT_A, "segredo da A")
    _memorizar(servidor, TENANT_B, "segredo da B")

    _enviar(servidor, ROTA_PURGE, {"tenant": TENANT_A, "hard": True})

    assert _consultar(servidor, TENANT_A) == []
    assert len(_consultar(servidor, TENANT_B)) == 1


def test_purge_hard_falso_so_fecha_a_instancia(contexto):
    _registro, servidor, diretorio = contexto
    _memorizar(servidor, TENANT_A, "segredo da A")

    status, dados = _enviar(servidor, ROTA_PURGE, {"tenant": TENANT_A, "hard": False})

    assert (status, dados) == (200, {"status": "purga_ok"})
    assert (diretorio / "tenants" / TENANT_A).exists()
    assert len(_consultar(servidor, TENANT_A)) == 1


def test_purge_sem_tenant_no_corpo_retorna_400(contexto):
    _registro, servidor, _diretorio = contexto

    status, dados = _enviar(servidor, ROTA_PURGE, {"hard": True})

    assert (status, dados) == (400, {"erro": "tenant_invalido"})


def test_purge_de_tenant_fora_da_allowlist_retorna_403(contexto):
    _registro, servidor, _diretorio = contexto

    status, dados = _enviar(servidor, ROTA_PURGE, {"tenant": TENANT_FORA, "hard": True})

    assert (status, dados) == (403, {"erro": "tenant_desconhecido"})


def test_purge_com_header_divergente_do_corpo_retorna_403(contexto):
    _registro, servidor, _diretorio = contexto

    status, dados = _enviar(
        servidor,
        ROTA_PURGE,
        {"tenant": TENANT_A, "hard": True},
        tenant=TENANT_B,
    )

    assert (status, dados) == (403, {"erro": "tenant_desconhecido"})
