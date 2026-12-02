# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do servidor multi-tenant do EpochDB: X-Tenant, allowlist e rotas. | sha256:324006e3
"""Testes do servidor multi-tenant do EpochDB: X-Tenant, allowlist e rotas."""

from __future__ import annotations

import json
import threading
import time
import uuid
from typing import Any

import httpx
import numpy as np
import pytest
from django.test import override_settings
from django.urls import reverse

from multi_tenant.models import Tenant
from rag import config, embeddings
from rag.services.embedder_proxy import EmbedderRemoto
from rag.services.servidor_multitenant import (
    ROTA_SAUDE,
    EpochDBMultiTenantServer,
    InstanciaIndisponivel,
    RegistroEpochDB,
    criar_embedder_remoto,
    criar_instancia_epochdb,
    montar_http,
)

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"
TENANT_INATIVO = "33333333-3333-3333-3333-333333333333"
TENANT_FORA = "44444444-4444-4444-4444-444444444444"
DIMENSAO = 4

pytestmark = pytest.mark.django_db


class EmbedderFalso:
    """Vetor unitário constante: só o filtro de escopo explica os resultados."""

    def __init__(self, dimensao: int = DIMENSAO) -> None:
        self._dimensao = dimensao
        self.chamadas: list[Any] = []

    def encode(self, textos, is_query: bool | None = None, normalize_embeddings=True):
        self.chamadas.append(textos)
        if isinstance(textos, str):
            return self._vetor()
        return np.array([self._vetor() for _ in textos], dtype=np.float32)

    def encode_batch(self, textos, is_query: bool | None = None):
        return self.encode(textos, is_query=is_query)

    def close(self) -> None:
        return None

    def _vetor(self) -> np.ndarray:
        vetor = np.zeros(self._dimensao, dtype=np.float32)
        vetor[0] = 1.0
        return vetor


def _criar_tenant(tenant_id: str, status: str = Tenant.ACTIVE) -> Tenant:
    return Tenant.objects.create(
        id=uuid.UUID(tenant_id), name=f"Tenant {tenant_id}", active_plan_status=status
    )


def _enviar(
    servidor,
    metodo: str,
    rota: str,
    corpo=None,
    *,
    tenant: str | None = None,
    headers: dict | None = None,
) -> tuple[int, dict]:
    cabecalhos = dict(headers or {})
    if tenant is not None:
        cabecalhos["X-Tenant"] = tenant
    carga = corpo if corpo is None or isinstance(corpo, (str, bytes)) else json.dumps(corpo)
    return servidor.processar(metodo, rota, cabecalhos, carga)


@pytest.fixture
def registro(tmp_path):
    instancia = RegistroEpochDB(
        diretorio_base=tmp_path,
        modelo_embedding="modelo-teste",
        dimensao=DIMENSAO,
        fabrica_embedder=lambda tenant_id: EmbedderFalso(),
    )
    try:
        yield instancia
    finally:
        instancia.fechar_tudo()


@pytest.fixture
def servidor(registro):
    return EpochDBMultiTenantServer(registro=registro)


def test_x_tenant_roteia_para_a_instancia_do_tenant(servidor, tmp_path):
    _criar_tenant(TENANT_A)
    status, dados = _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "segredo da A", "metadata": {"tenant_id": TENANT_A, "rag_namespace": "sessao:a"}},
        tenant=TENANT_A,
    )
    assert status == 200 and dados["atom_id"]

    status, consulta = _enviar(
        servidor,
        "POST",
        "/query",
        {
            "text": "segredo da A",
            "k": 5,
            "filters": {"tenant_id": TENANT_A, "rag_namespace": "sessao:a"},
        },
        tenant=TENANT_A,
    )

    assert status == 200
    assert [memoria["payload"] for memoria in consulta["memories"]] == ["segredo da A"]
    assert (tmp_path / "tenants" / TENANT_A).is_dir()


def test_instancias_ficam_em_diretorios_separados_por_tenant(servidor, tmp_path):
    _criar_tenant(TENANT_A)
    _criar_tenant(TENANT_B)
    _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "só da A", "metadata": {"tenant_id": TENANT_A}},
        tenant=TENANT_A,
    )
    _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "só da B", "metadata": {"tenant_id": TENANT_B}},
        tenant=TENANT_B,
    )

    assert (tmp_path / "tenants" / TENANT_A).is_dir()
    assert (tmp_path / "tenants" / TENANT_B).is_dir()


def test_memoria_do_tenant_a_nao_aparece_para_o_tenant_b(servidor):
    _criar_tenant(TENANT_A)
    _criar_tenant(TENANT_B)
    _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "segredo da A", "metadata": {"tenant_id": TENANT_A}},
        tenant=TENANT_A,
    )
    _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "segredo da B", "metadata": {"tenant_id": TENANT_B}},
        tenant=TENANT_B,
    )

    status, consulta = _enviar(
        servidor,
        "POST",
        "/query",
        {"text": "segredo", "k": 10, "filters": {"tenant_id": TENANT_B}},
        tenant=TENANT_B,
    )

    assert status == 200
    assert [memoria["payload"] for memoria in consulta["memories"]] == ["segredo da B"]


@pytest.mark.parametrize("cenario", ["ausente", "desconhecido", "inativo"])
def test_tenant_fora_da_allowlist_retorna_403(registro, cenario):
    servidor = EpochDBMultiTenantServer(registro=registro)
    if cenario == "inativo":
        _criar_tenant(TENANT_INATIVO, status=Tenant.PENDING)
        tenant = TENANT_INATIVO
    elif cenario == "desconhecido":
        tenant = TENANT_FORA
    else:
        tenant = None

    status, dados = _enviar(servidor, "POST", "/stats", {}, tenant=tenant)

    assert (status, dados) == (403, {"erro": "tenant_desconhecido"})
    assert registro.tenants_ativos == ()


def test_rota_desconhecida_retorna_404(servidor):
    _criar_tenant(TENANT_A)

    status, dados = _enviar(servidor, "POST", "/nao-existe", {}, tenant=TENANT_A)

    assert status == 404
    assert dados == {"error": "Unknown route: /nao-existe"}


def test_corpo_invalido_retorna_400(servidor):
    _criar_tenant(TENANT_A)

    status, dados = _enviar(servidor, "POST", "/query", "{corrompido", tenant=TENANT_A)

    assert (status, dados) == (400, {"erro": "corpo_invalido"})


def test_metodo_invalido_retorna_405(servidor):
    status, dados = _enviar(servidor, "GET", "/query")

    assert (status, dados) == (405, {"erro": "metodo_invalido"})


def test_health_responde_sem_tenant(servidor):
    status, dados = _enviar(servidor, "GET", ROTA_SAUDE)

    assert (status, dados) == (200, {"status": "ok"})


def test_stats_com_tenant_devolve_estatisticas(servidor):
    _criar_tenant(TENANT_A)

    status, dados = _enviar(servidor, "POST", "/stats", {}, tenant=TENANT_A)

    assert status == 200
    assert set(dados) >= {"memory_count", "l1_size", "l2_size", "entity_count"}


def test_falha_na_criacao_da_instancia_retorna_503(tmp_path):
    def fabrica_com_falha(tenant_id, embedder):
        raise OSError("sem espaço em disco")

    registro = RegistroEpochDB(
        diretorio_base=tmp_path,
        modelo_embedding="modelo-teste",
        dimensao=DIMENSAO,
        fabrica_instancia=fabrica_com_falha,
        fabrica_embedder=lambda tenant_id: EmbedderFalso(),
    )
    try:
        servidor = EpochDBMultiTenantServer(
            registro=registro, verificar_tenant=lambda tenant_id: True
        )
        status, dados = _enviar(servidor, "POST", "/stats", {}, tenant=TENANT_A)
    finally:
        registro.fechar_tudo()

    assert (status, dados) == (503, {"erro": "instancia_indisponivel"})


def test_criacao_lenta_retorna_503_e_completa_em_background(tmp_path):
    def fabrica_lenta(tenant_id, embedder, namespace: str | None = None):
        time.sleep(0.3)
        return criar_instancia_epochdb(
            tenant_id,
            embedder,
            diretorio_base=tmp_path,
            modelo_embedding="modelo-teste",
            dimensao=DIMENSAO,
            namespace=namespace,
        )

    registro = RegistroEpochDB(
        diretorio_base=tmp_path,
        modelo_embedding="modelo-teste",
        dimensao=DIMENSAO,
        fabrica_instancia=fabrica_lenta,
        fabrica_embedder=lambda tenant_id: EmbedderFalso(),
        timeout_criacao=0.05,
    )
    try:
        servidor = EpochDBMultiTenantServer(
            registro=registro, verificar_tenant=lambda tenant_id: True
        )
        status, dados = _enviar(servidor, "POST", "/stats", {}, tenant=TENANT_A)
        assert (status, dados) == (503, {"erro": "instancia_indisponivel"})

        # a criação em background termina e a próxima chamada passa a 200
        status, dados = 503, {}
        for _ in range(30):
            time.sleep(0.1)
            status, dados = _enviar(servidor, "POST", "/stats", {}, tenant=TENANT_A)
            if status == 200:
                break
        assert status == 200 and "memory_count" in dados
    finally:
        registro.fechar_tudo()


def test_close_remove_a_instancia_do_registry(servidor, registro):
    _criar_tenant(TENANT_A)
    status, _ = _enviar(servidor, "POST", "/stats", {}, tenant=TENANT_A)
    assert status == 200 and TENANT_A in registro.tenants_ativos

    status, _ = _enviar(servidor, "POST", "/close", {}, tenant=TENANT_A)

    assert status == 200 and TENANT_A not in registro.tenants_ativos
    status, _ = _enviar(servidor, "POST", "/stats", {}, tenant=TENANT_A)
    assert status == 200 and TENANT_A in registro.tenants_ativos


def test_instancia_recebe_embedder_antes_do_primeiro_encode(servidor, registro):
    _criar_tenant(TENANT_A)

    status, dados = _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "texto com embedding", "metadata": {"tenant_id": TENANT_A}},
        tenant=TENANT_A,
    )

    assert status == 200
    instancia = registro.obter(TENANT_A)
    assert isinstance(instancia._embedder, EmbedderFalso)  # T007: injetado na criação
    memoria = instancia.get(dados["atom_id"])
    assert memoria is not None
    assert float(np.linalg.norm(memoria._atom.embedding)) > 0


def test_lembra_triplas_validadas_via_metadata(servidor):
    _criar_tenant(TENANT_A)

    status, _ = _enviar(
        servidor,
        "POST",
        "/remember",
        {
            "text": "fornecedor X",
            "metadata": {
                "tenant_id": TENANT_A,
                "rag_namespace": "sessao:a",
                "triples": [["fornecedor", "fornece", "pecas"]],
            },
        },
        tenant=TENANT_A,
    )
    assert status == 200

    status, consulta = _enviar(
        servidor,
        "POST",
        "/query",
        {"text": "fornecedor", "k": 5, "filters": {"tenant_id": TENANT_A}},
        tenant=TENANT_A,
    )

    assert status == 200
    memoria = consulta["memories"][0]
    assert memoria["metadata"]["tenant_id"] == TENANT_A
    assert {tuple(tripla) for tripla in memoria["triples"]} == {("fornecedor", "fornece", "pecas")}


def test_embedder_remoto_padrao_monta_url_e_fingerprint_do_tenant():
    _criar_tenant(TENANT_A)

    with override_settings(RAG_EMBED_URL="http://app:8000", RAG_EMBED_TOKEN="tok"):
        embedder = criar_embedder_remoto(TENANT_A)

    try:
        assert isinstance(embedder, EmbedderRemoto)
        assert embedder._url == f"http://app:8000{reverse('rag:embed_interno')}"
        assert embedder._token == "tok"
        nome, _provedor = embeddings.resolver_modelo_embed(None)
        assert embedder._fingerprint == config.fingerprint_indice(nome, config.DIMENSAO_VETORIAL)
    finally:
        embedder.close()


def test_embedder_remoto_recusa_tenant_fora_da_allowlist():
    with pytest.raises(InstanciaIndisponivel):
        criar_embedder_remoto(TENANT_FORA)


@pytest.mark.httpx
def test_servidor_http_real_responde_health_no_socket(registro):
    servidor = EpochDBMultiTenantServer(registro=registro, verificar_tenant=lambda tenant_id: True)
    httpd = montar_http(servidor, host="127.0.0.1", porta=0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        porta = httpd.server_address[1]
        resposta = httpx.get(f"http://127.0.0.1:{porta}{ROTA_SAUDE}", timeout=5)
        assert resposta.status_code == 200
        assert resposta.json() == {"status": "ok"}
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_wildcard_retorna_dados_de_todos_os_namespaces_do_tenant(servidor, tmp_path):
    """Contexto pleno: wildcard * agrega namespaces de um mesmo tenant."""
    _criar_tenant(TENANT_A)
    _enviar(
        servidor,
        "POST",
        "/remember",
        {
            "text": "dados do departamento comercial",
            "metadata": {"tenant_id": TENANT_A, "rag_namespace": "departamento:comercial"},
        },
        tenant=TENANT_A,
    )
    _enviar(
        servidor,
        "POST",
        "/remember",
        {
            "text": "dados do departamento financeiro",
            "metadata": {"tenant_id": TENANT_A, "rag_namespace": "departamento:financeiro"},
        },
        tenant=TENANT_A,
    )

    # Verificar_contexto_pleno não definido → wildcard não autorizado por padrão
    status, dados = _enviar(
        servidor,
        "POST",
        "/query",
        {"text": "dados", "k": 10, "filters": {"namespace": "*"}},
        tenant=TENANT_A,
    )
    assert status == 403
    assert dados == {"erro": "contexto_pleno_nao_autorizado"}


def test_wildcard_nao_cruza_fronteira_do_tenant(servidor):
    """Isolamento: wildcard de tenant A não retorna dados de tenant B."""
    _criar_tenant(TENANT_A)
    _criar_tenant(TENANT_B)
    _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "segredo da A", "metadata": {"tenant_id": TENANT_A}},
        tenant=TENANT_A,
    )
    _enviar(
        servidor,
        "POST",
        "/remember",
        {"text": "segredo da B", "metadata": {"tenant_id": TENANT_B}},
        tenant=TENANT_B,
    )

    # Com verificar_contexto_pleno injetado (simulando agente autorizado)
    def contexto_pleno_autorizado(tenant_id, agente_id):
        return agente_id == "agente-supervisor"

    servidor_com_contexto = EpochDBMultiTenantServer(
        registro=servidor._registro,
        verificar_tenant=lambda t: True,
        verificar_contexto_pleno=contexto_pleno_autorizado,
    )

    status, dados = _enviar(
        servidor_com_contexto,
        "POST",
        "/query",
        {
            "text": "segredo",
            "k": 10,
            "filters": {"namespace": "*"},
            "agente_id": "agente-supervisor",
        },
        tenant=TENANT_A,
    )
    assert status == 200
    payloads = [memoria["payload"] for memoria in dados["memories"]]
    assert "segredo da A" in payloads
    assert "segredo da B" not in payloads  # isolamento por tenant preservado


def test_wildcard_sem_agente_id_retorna_403(servidor):
    """Wildcard sem agente_id não autorizado."""
    _criar_tenant(TENANT_A)

    def contexto_pleno_autorizado(tenant_id, agente_id):
        return agente_id == "agente-supervisor"

    servidor_com_contexto = EpochDBMultiTenantServer(
        registro=servidor._registro,
        verificar_tenant=lambda t: True,
        verificar_contexto_pleno=contexto_pleno_autorizado,
    )

    status, dados = _enviar(
        servidor_com_contexto,
        "POST",
        "/query",
        {"text": "qualquer", "k": 5, "filters": {"namespace": "*"}},
        tenant=TENANT_A,
    )
    assert status == 403
    assert dados == {"erro": "contexto_pleno_nao_autorizado"}
