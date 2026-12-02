# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do cliente remoto do EpochDB: X-Tenant, erros e retry. | sha256:39f3fdbc
"""Testes do cliente remoto do EpochDB: X-Tenant, erros e retry."""

import json

import httpx
import pytest

from rag.contracts import ServidorIndisponivel, TenantDesconhecido, ValidacaoEpochDB
from rag.services.cliente_epochdb import RemoteEpochDB

TENANT = "11111111-1111-1111-1111-111111111111"
HOST = "epochdb"
PORT = 8080

MEMORIA_JSON = {
    "id": "mem-1",
    "payload": "conteúdo indexado",
    "payload_type": "text",
    "metadata": {"tenant_id": TENANT, "rag_namespace": "sessao:a"},
    "triples": [["entidade", "relaciona", "outra"]],
}


def _cliente(requisicoes, respostas):
    """Transporte falso: registra requisições e devolve a fila de respostas."""

    def responder(requisicao: httpx.Request) -> httpx.Response:
        corpo = json_da_requisicao(requisicao)
        requisicoes.append(
            {"rota": requisicao.url.path, "corpo": corpo, "headers": dict(requisicao.headers)}
        )
        status, dados = respostas.pop(0)
        return httpx.Response(status, json=dados, request=requisicao)

    return httpx.Client(transport=httpx.MockTransport(responder))


def json_da_requisicao(requisicao: httpx.Request) -> dict:
    return json.loads(requisicao.content or b"{}")


def _criar(requisicoes, respostas, **kwargs):
    kwargs.setdefault("tentativas", 3)
    kwargs.setdefault("espera", lambda segundos: None)
    kwargs.setdefault("cliente", _cliente(requisicoes, respostas))
    return RemoteEpochDB(
        host=HOST,
        port=PORT,
        tenant_id=TENANT,
        namespace="sessao:a",
        **kwargs,
    )


def test_busca_envia_x_tenant_e_normaliza_a_memoria():
    requisicoes, respostas = [], [(200, {"memories": [MEMORIA_JSON]})]
    cliente = _criar(requisicoes, respostas)

    memorias = cliente.buscar("consulta do agente", limite=3)

    assert requisicoes[0]["rota"] == "/query"
    assert requisicoes[0]["headers"]["x-tenant"] == TENANT
    assert memorias[0].id == "mem-1"
    assert memorias[0].text == "conteúdo indexado"
    assert memorias[0].metadata["tenant_id"] == TENANT
    assert memorias[0].triples == (("entidade", "relaciona", "outra"),)


def test_filtros_sempre_carryam_tenant_e_namespace():
    requisicoes, respostas = [], [(200, {"memories": []})]
    cliente = _criar(requisicoes, respostas)

    cliente.buscar("consulta", filtros={"tenant_id": TENANT, "rag_namespace": "sessao:a"})

    filtros = requisicoes[0]["corpo"]["filters"]
    assert filtros["tenant_id"] == TENANT
    assert filtros["rag_namespace"] == "sessao:a"


def test_filtro_de_escopo_divergente_falha_antes_da_rede():
    requisicoes, respostas = [], []
    cliente = _criar(requisicoes, respostas)

    with pytest.raises(ValueError, match="corresponde ao escopo"):
        cliente.buscar("consulta", filtros={"tenant_id": "outro-tenant"})

    assert requisicoes == []


def test_guardar_e_enviar_lote_usam_as_rotas_do_upstream():
    requisicoes, respostas = (
        [],
        [
            (200, {"atom_id": "mem-1"}),
            (200, {"atom_ids": ["a", "b"]}),
        ],
    )
    cliente = _criar(requisicoes, respostas)

    identificador = cliente.guardar(
        "chunk",
        metadados={"origem": "doc.md"},
        triplas=[("a", "r", "b")],
    )
    identificadores = cliente.guardar_lote([{"texto": "um"}, {"texto": "dois"}])

    assert identificador == "mem-1"
    assert identificadores == ["a", "b"]
    assert requisicoes[0]["rota"] == "/remember"
    assert requisicoes[0]["corpo"]["metadata"]["triples"] == [["a", "r", "b"]]
    assert requisicoes[1]["rota"] == "/remember_batch"
    assert [item["text"] for item in requisicoes[1]["corpo"]["items"]] == ["um", "dois"]


def test_grafo_usa_multi_hop_com_saltos():
    requisicoes, respostas = [], [(200, {"memories": [MEMORIA_JSON]})]
    cliente = _criar(requisicoes, respostas)

    cliente.buscar_grafo("relação", saltos=3, limite=2)

    corpo = requisicoes[0]["corpo"]
    assert requisicoes[0]["rota"] == "/multi_hop"
    assert corpo["hops"] == 3
    assert corpo["k"] == 2


def test_403_vira_tenant_desconhecido_sem_retry():
    requisicoes, respostas = [], [(403, {"erro": "tenant_desconhecido"})]
    cliente = _criar(requisicoes, respostas)

    with pytest.raises(TenantDesconhecido) as exc:
        cliente.buscar("consulta")

    assert TENANT in str(exc.value)
    assert len(requisicoes) == 1


def test_400_vira_validacao_sem_retry():
    requisicoes, respostas = [], [(400, {"erro": "corpo invalido"})]
    cliente = _criar(requisicoes, respostas)

    with pytest.raises(ValidacaoEpochDB, match="corpo invalido"):
        cliente.buscar("consulta")

    assert len(requisicoes) == 1


def test_503_retenta_com_backoff_ate_responder():
    requisicoes, respostas = (
        [],
        [(503, {"erro": "instancia_indisponivel"}), (200, {"memories": []})],
    )
    esperas: list[int] = []
    cliente = _criar(requisicoes, respostas, espera=esperas.append)

    assert cliente.buscar("consulta") == []
    assert len(requisicoes) == 2
    assert esperas == [1]


def test_503_esgotado_vira_servidor_indisponivel():
    requisicoes, respostas = [], [(503, {}), (503, {}), (503, {})]
    esperas: list[int] = []
    cliente = _criar(requisicoes, respostas, espera=esperas.append)

    with pytest.raises(ServidorIndisponivel):
        cliente.buscar("consulta")

    assert len(requisicoes) == 3
    assert esperas == [1, 2]


def test_sem_servidor_vira_servidor_indisponivel():
    def falhar(_requisicao: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    cliente = RemoteEpochDB(
        host=HOST,
        port=PORT,
        tenant_id=TENANT,
        namespace="sessao:a",
        cliente=httpx.Client(transport=httpx.MockTransport(falhar)),
        tentativas=2,
        espera=lambda segundos: None,
    )

    with pytest.raises(ServidorIndisponivel):
        cliente.buscar("consulta")


def test_timeout_vira_servidor_indisponivel_apos_as_tentativas():
    tentativas: list[int] = []
    esperas: list[int] = []

    def estourar(_requisicao: httpx.Request) -> httpx.Response:
        tentativas.append(1)
        raise httpx.ReadTimeout("esgotou o tempo")

    cliente = RemoteEpochDB(
        host=HOST,
        port=PORT,
        tenant_id=TENANT,
        namespace="sessao:a",
        cliente=httpx.Client(transport=httpx.MockTransport(estourar)),
        tentativas=2,
        espera=esperas.append,
    )

    with pytest.raises(ServidorIndisponivel, match="ReadTimeout"):
        cliente.buscar("consulta")

    assert len(tentativas) == 2
    assert esperas == [1]


def test_apagar_envia_hard_conforme_o_modo():
    requisicoes, respostas = [], [(200, {"status": "ok"}), (200, {"status": "ok"})]
    cliente = _criar(requisicoes, respostas)

    cliente.apagar("mem-1", permanente=True)
    cliente.apagar("mem-2", permanente=False)

    assert requisicoes[0]["rota"] == "/delete"
    assert requisicoes[0]["corpo"] == {"memory_id": "mem-1", "hard": True}
    assert requisicoes[1]["corpo"]["hard"] is False


def test_token_opcional_vai_no_header_quando_configurado():
    requisicoes, respostas = [], [(200, {"memories": []})]
    cliente = _criar(requisicoes, respostas, token="segredo-do-wrapper")

    cliente.buscar("consulta")

    assert requisicoes[0]["headers"]["authorization"] == "Bearer segredo-do-wrapper"
    assert requisicoes[0]["headers"]["x-tenant"] == TENANT


def test_sem_token_nao_ha_header_de_autorizacao():
    requisicoes, respostas = [], [(200, {"memories": []})]
    cliente = _criar(requisicoes, respostas)

    cliente.buscar("consulta")

    assert "authorization" not in requisicoes[0]["headers"]


def test_contexto_pleno_envia_namespace_wildcard_para_o_servidor():
    """Contexto pleno: cliente envia namespace=* nos filtros para consulta agregada."""
    requisicoes, respostas = [], [(200, {"memories": [MEMORIA_JSON]})]
    cliente = _criar(requisicoes, respostas)

    memorias = cliente.buscar("consulta agregada", contexto_pleno=True)

    assert requisicoes[0]["rota"] == "/query"
    filtros = requisicoes[0]["corpo"]["filters"]
    assert filtros["namespace"] == "*"
    assert filtros["tenant_id"] == TENANT
    assert memorias[0].id == "mem-1"
