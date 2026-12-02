# TRACE: 008-alta-coesao-baixo-acoplamento | Matriz de isolamento do EpochDB: dois tenants, agentes, sessões e camadas. | sha256:2e312aa6
"""Matriz de isolamento do EpochDB: dois tenants, agentes, sessões e camadas."""

from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from rag.services.backend_epochdb import RepositorioRagEpochDB
from rag.services.escopo_epochdb import resolver_fontes_recuperacao
from rag.services.recuperador_epochdb import RecuperadorRagEpochDB

TENANT_A = "11111111-1111-1111-1111-111111111111"
TENANT_B = "22222222-2222-2222-2222-222222222222"
AGENTE_1 = "aaaaaaaa-0000-0000-0000-000000000001"
AGENTE_2 = "aaaaaaaa-0000-0000-0000-000000000002"
SESSAO_1 = "bbbbbbbb-0000-0000-0000-000000000001"
SESSAO_2 = "bbbbbbbb-0000-0000-0000-000000000002"
DEPARTAMENTO_A = "cccccccc-0000-0000-0000-000000000001"
FINGERPRINT = "modelo-local-v1"
DIMENSAO = 3


def _cliente_falso(requisicoes: list) -> httpx.Client:
    """Embedder HTTP falso: vetor fixo por lote (isolamento é do filtro)."""

    def responder(requisicao: httpx.Request) -> httpx.Response:
        dados = json.loads(requisicao.content)
        requisicoes.append(dados)
        vetores = [[1.0, 0.0, 0.0] for _ in dados["textos"]]
        return httpx.Response(
            200,
            json={"vetores": vetores, "dim": DIMENSAO, "fingerprint": FINGERPRINT},
            request=requisicao,
        )

    return httpx.Client(transport=httpx.MockTransport(responder))


@pytest.fixture
def contexto(tmp_path):
    """Recuperador real sobre EpochDB (uma instância cacheada por namespace)."""
    requisicoes: list[dict[str, Any]] = []
    cache: dict[tuple[str, str], RepositorioRagEpochDB] = {}

    def fabrica(tenant_id: str, namespace: str) -> RepositorioRagEpochDB:
        chave = (tenant_id, namespace)
        if chave not in cache:
            cache[chave] = RepositorioRagEpochDB(
                diretorio=str(tmp_path),
                tenant_id=tenant_id,
                namespace=namespace,
                modelo_embedding="modelo-remoto",
                dimensao=DIMENSAO,
                fingerprint=FINGERPRINT,
                url_embedder="http://app/internal/embed/",
                cliente_http=_cliente_falso(requisicoes),
            )
        return cache[chave]

    recuperador = RecuperadorRagEpochDB(fabrica_repositorio=fabrica)
    try:
        yield recuperador, fabrica
    finally:
        for repositorio in cache.values():
            repositorio.fechar()


def _metadados(**escopo: str) -> dict[str, Any]:
    return dict(escopo)


def test_memoria_privada_nao_cruza_tenant_agente_sessao(contexto):
    recuperador, fabrica = contexto
    namespace = f"sessao:{AGENTE_1}:{SESSAO_1}"
    fabrica(TENANT_A, namespace).guardar(
        "segredo privado da A",
        metadados=_metadados(
            tipo_escopo="sessao",
            agent_template_id=AGENTE_1,
            session_id=SESSAO_1,
        ),
    )

    def buscar(tenant_id: str, agente_id: str, sessao_id: str):
        return recuperador.buscar(
            tenant_id=tenant_id,
            agente_id=agente_id,
            sessao_id=sessao_id,
            departamento_id=None,
            consulta="segredo",
            camadas=None,
            limite=10,
        )

    encontrados = buscar(TENANT_A, AGENTE_1, SESSAO_1)
    assert [resultado.texto for resultado in encontrados] == ["segredo privado da A"]
    assert encontrados[0].fonte == "sessao"

    assert buscar(TENANT_A, AGENTE_1, SESSAO_2) == []  # outra sessão do agente
    assert buscar(TENANT_A, AGENTE_2, SESSAO_1) == []  # outro agente do tenant
    assert buscar(TENANT_B, AGENTE_1, SESSAO_1) == []  # outro tenant


def test_camada_departamento_exige_flag_e_id_dentro_do_tenant(contexto):
    recuperador, fabrica = contexto
    fabrica(TENANT_A, f"departamento:{DEPARTAMENTO_A}").guardar(
        "política do departamento",
        metadados=_metadados(
            tipo_escopo="departamento",
            department_id=DEPARTAMENTO_A,
        ),
    )

    def buscar(**kwargs: Any):
        return recuperador.buscar(
            tenant_id=TENANT_A,
            agente_id=AGENTE_1,
            sessao_id=SESSAO_1,
            departamento_id=kwargs.pop("departamento_id", DEPARTAMENTO_A),
            consulta="política",
            **kwargs,
        )

    assert buscar(camadas=None) == []  # flag ausente = deny
    encontrados = buscar(camadas=["departamento"])
    assert [resultado.texto for resultado in encontrados] == ["política do departamento"]
    assert encontrados[0].fonte == "departamento"

    with pytest.raises(ValueError, match="departamento_id"):
        recuperador.buscar(
            tenant_id=TENANT_A,
            agente_id=AGENTE_1,
            sessao_id=SESSAO_1,
            departamento_id=None,
            consulta="política",
            camadas=["departamento"],
        )


def test_empresa_e_negada_por_padrao_e_nao_cruza_tenant(contexto):
    recuperador, fabrica = contexto
    fabrica(TENANT_A, "empresa").guardar(
        "política corporativa",
        metadados=_metadados(tipo_escopo="empresa"),
    )

    def buscar(tenant_id: str, camadas: list[str] | None):
        return recuperador.buscar(
            tenant_id=tenant_id,
            agente_id=AGENTE_1,
            sessao_id=SESSAO_1,
            departamento_id=None,
            consulta="política",
            camadas=camadas,
            limite=10,
        )

    assert buscar(TENANT_A, None) == []  # empresa não é implícita

    encontrados = buscar(TENANT_A, ["empresa"])
    assert [resultado.texto for resultado in encontrados] == ["política corporativa"]
    assert encontrados[0].fonte == "empresa"

    assert buscar(TENANT_B, ["empresa"]) == []  # mesma camada, outro tenant


def test_escopo_forjado_falha_na_escrita_na_busca_e_no_resolver(contexto):
    _recuperador, fabrica = contexto
    repositorio = fabrica(TENANT_A, f"sessao:{AGENTE_1}:{SESSAO_1}")

    with pytest.raises(ValueError, match="Metadado tenant_id"):
        repositorio.guardar("forjado", metadados={"tenant_id": TENANT_B})
    with pytest.raises(ValueError, match="Filtro tenant_id"):
        repositorio.buscar("consulta", filtros={"tenant_id": TENANT_B})
    with pytest.raises(ValueError, match="Metadado rag_namespace"):
        repositorio.guardar(
            "forjado", metadados={"rag_namespace": "sessao:outra-agente:outra-sessao"}
        )

    with pytest.raises(ValueError, match="Identificador inválido para tenant_id"):
        resolver_fontes_recuperacao(
            tenant_id="empresa-de-outras",
            agente_id=AGENTE_1,
            sessao_id=SESSAO_1,
            departamento_id=None,
            camadas=None,
        )
    with pytest.raises(ValueError, match="Camadas de RAG desconhecidas"):
        resolver_fontes_recuperacao(
            tenant_id=TENANT_A,
            agente_id=AGENTE_1,
            sessao_id=SESSAO_1,
            departamento_id=None,
            camadas=["patrocinador"],
        )
