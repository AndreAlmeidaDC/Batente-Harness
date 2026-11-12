# TRACE: 008-alta-coesao-baixo-acoplamento | Testes das fontes de recuperação e namespaces do EpochDB. | sha256:b77c0c11
"""Testes das fontes de recuperação e namespaces do EpochDB."""

import pytest

from rag.services.escopo_epochdb import (
    filtros_escopo,
    metadados_escopo,
    resolver_fontes_recuperacao,
)

TENANT_ID = "00000000-0000-0000-0000-000000000001"
AGENTE_ID = "00000000-0000-0000-0000-000000000002"
SESSAO_ID = "00000000-0000-0000-0000-000000000003"
DEPARTAMENTO_ID = "00000000-0000-0000-0000-000000000004"


def test_sessao_privada_e_fonte_unica_sem_camadas_compartilhadas():
    fontes = resolver_fontes_recuperacao(
        tenant_id=TENANT_ID,
        agente_id=AGENTE_ID,
        sessao_id=SESSAO_ID,
        departamento_id=DEPARTAMENTO_ID,
        camadas=[],
    )

    assert len(fontes) == 1
    assert fontes[0].nome == "sessao"
    assert fontes[0].namespace == f"sessao:{AGENTE_ID}:{SESSAO_ID}"
    assert fontes[0].filtros == {
        "tenant_id": TENANT_ID,
        "tipo_escopo": "sessao",
        "agent_template_id": AGENTE_ID,
        "session_id": SESSAO_ID,
    }


def test_fontes_compartilhadas_sao_limitadas_as_camadas_habilitadas():
    fontes = resolver_fontes_recuperacao(
        tenant_id=TENANT_ID,
        agente_id=AGENTE_ID,
        sessao_id=SESSAO_ID,
        departamento_id=DEPARTAMENTO_ID,
        camadas=["departamento"],
    )

    assert [fonte.nome for fonte in fontes] == ["sessao", "departamento"]
    assert fontes[1].namespace == f"departamento:{DEPARTAMENTO_ID}"
    assert fontes[1].filtros == {
        "tenant_id": TENANT_ID,
        "tipo_escopo": "departamento",
        "department_id": DEPARTAMENTO_ID,
    }


def test_acesso_a_empresa_exige_habilitacao_explicita():
    fontes = resolver_fontes_recuperacao(
        tenant_id=TENANT_ID,
        agente_id=AGENTE_ID,
        sessao_id=SESSAO_ID,
        departamento_id=DEPARTAMENTO_ID,
        camadas=["empresa"],
    )

    assert [fonte.nome for fonte in fontes] == ["sessao", "empresa"]
    assert fontes[1].namespace == "empresa"
    assert fontes[1].filtros == {"tenant_id": TENANT_ID, "tipo_escopo": "empresa"}


@pytest.mark.parametrize("identificador", ["../outro-tenant", "", "not-a-uuid"])
def test_identificadores_invalidos_nao_viram_namespace(identificador):
    with pytest.raises(ValueError):
        resolver_fontes_recuperacao(
            tenant_id=identificador,
            agente_id=AGENTE_ID,
            sessao_id=SESSAO_ID,
            departamento_id=DEPARTAMENTO_ID,
            camadas=[],
        )


def test_camada_desconhecida_falha_sem_ampliar_permissao():
    with pytest.raises(ValueError):
        resolver_fontes_recuperacao(
            tenant_id=TENANT_ID,
            agente_id=AGENTE_ID,
            sessao_id=SESSAO_ID,
            departamento_id=DEPARTAMENTO_ID,
            camadas=["todos"],
        )


def test_metadados_escopo_fixa_tenant_e_namespace():
    resultado = metadados_escopo({"origem": "doc.md"}, tenant_id=TENANT_ID, namespace="sessao-x")

    assert resultado["origem"] == "doc.md"
    assert resultado["tenant_id"] == TENANT_ID
    assert resultado["rag_namespace"] == "sessao-x"


def test_metadados_escopo_recusa_outra_origem():
    with pytest.raises(ValueError, match="Metadado tenant_id"):
        metadados_escopo({"tenant_id": "outro-tenant"}, tenant_id=TENANT_ID, namespace="sessao-x")


def test_filtros_escopo_fixa_e_recusa_divergencia():
    assert filtros_escopo(None, tenant_id=TENANT_ID, namespace="sessao-x") == {
        "tenant_id": TENANT_ID,
        "rag_namespace": "sessao-x",
    }

    with pytest.raises(ValueError, match="Filtro rag_namespace"):
        filtros_escopo({"rag_namespace": "outra-sessao"}, tenant_id=TENANT_ID, namespace="sessao-x")
