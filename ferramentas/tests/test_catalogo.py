# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do catálogo único de ferramentas (T130). | sha256:f2a85e32
"""Testes do catálogo único de ferramentas (T130).

Cobre: taxonomia de risco, campo ``risco`` em ``ToolEspec``, reconciliação
de ``HARNESS_TOOLS`` com o catálogo e composição das fontes em
``catalogo_agente`` (schema, categoria, risco e escopo em toda tool).
"""

import pytest

from agente_runtime.models import AgentTemplate
from ferramentas import toolbus
from ferramentas.catalogo import (
    FONTES,
    ItemCatalogo,
    catalogo_agente,
    specs_plugins,
)
from ferramentas.models import RestToolConfig
from ferramentas.toolbus import classificar_risco, obter_ferramenta
from multi_tenant.models import Department, Tenant


@pytest.fixture
def agente(db):
    tenant = Tenant.objects.create(name="Catalogo Teste", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="Financeiro")
    return AgentTemplate.objects.create(
        department=dept,
        name="Agente Catalogo",
        tool_allowlist=["analise_sql"],
    )


# -- taxonomia de risco ------------------------------------------------------


def test_classificar_risco_regras():
    assert classificar_risco("nativo", False) == "baixo"
    assert classificar_risco("builtin", False) == "baixo"
    assert classificar_risco("rest", False) == "medio"
    assert classificar_risco("mcp", False) == "medio"
    assert classificar_risco("plugin:qualquer", False) == "medio"
    # aprovação pendente vence qualquer fonte
    assert classificar_risco("builtin", True) == "alto"
    assert classificar_risco("rest", True) == "alto"
    assert classificar_risco("plugin:x", True) == "alto"


def test_spec_registrada_deriva_risco():
    assert obter_ferramenta("comm_skill").risco == "alto"  # requer_aprovacao
    assert obter_ferramenta("analise_sql").risco == "baixo"
    assert obter_ferramenta("data_hora_atual").risco == "baixo"


def test_toda_spec_registrada_tem_os_quatro_atributos():
    for spec in toolbus.listar_ferramentas():
        assert spec.esquema is not None, spec.nome
        assert spec.categoria, spec.nome
        assert spec.risco in {"baixo", "medio", "alto"}, spec.nome
        assert spec.escopo, spec.nome


def test_harness_tools_subset_do_catalogo():
    """T130: HARNESS_TOOLS só pode conter nomes com spec registrada."""
    registrados = set(toolbus.nomes_disponiveis())
    orfaos = toolbus.HARNESS_TOOLS - registrados
    assert not orfaos, f"HARNESS_TOOLS sem spec registrada: {sorted(orfaos)}"


# -- composição do catálogo --------------------------------------------------


def test_catalogo_agente_compoe_fontes_e_preenche_atributos(agente):
    itens = catalogo_agente(agente)
    assert itens, "catálogo ao menos com as built-in"
    fontes = {item.fonte for item in itens}
    assert fontes <= set(FONTES)
    assert "builtin" in fontes
    for item in itens:
        assert item.completos(), f"item incompleto: {item}"
        assert item.fonte in FONTES


def test_catalogo_agente_ordena_por_fonte_e_nome(agente):
    itens = catalogo_agente(agente)
    chaves = [(item.fonte, item.nome) for item in itens]
    assert chaves == sorted(chaves)


def test_catalogo_agente_inclui_rest_com_risco_e_escopo(agente):
    tenant = agente.department.tenant
    RestToolConfig.objects.create(
        tenant=tenant,
        nome="API Leitura",
        descricao="Consulta externa",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
        requer_aprovacao=False,
    )
    RestToolConfig.objects.create(
        tenant=tenant,
        nome="API Escrita",
        method="POST",
        url="https://httpbin.org/post",
        auth_type="none",
        requer_aprovacao=True,
    )

    itens = {i.nome: i for i in catalogo_agente(agente)}
    leitura = itens["rest_api_leitura"]
    escrita = itens["rest_api_escrita"]

    assert leitura.fonte == "rest"
    assert leitura.categoria == "rest"
    assert leitura.escopo == ("tenant",)
    assert leitura.risco == "medio"
    assert leitura.requer_aprovacao is False
    assert leitura.esquema is not None

    assert escrita.risco == "alto"
    assert escrita.requer_aprovacao is True


def test_catalogo_rest_de_outro_tenant_nao_aparece(agente, db):
    outro = Tenant.objects.create(name="Outra PME", active_plan_status="ACTIVE")
    RestToolConfig.objects.create(
        tenant=outro,
        nome="API Alheia",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
    )
    nomes = {i.nome for i in catalogo_agente(agente)}
    assert "rest_api_alheia" not in nomes


def test_specs_plugins_vazio_quando_sem_plugins(agente):
    assert specs_plugins(agente, {}) == []


def test_catalogo_item_estrutura():
    item = ItemCatalogo(
        nome="x",
        descricao="d",
        esquema=dict,
        categoria="rest",
        risco="medio",
        escopo=("tenant",),
        fonte="rest",
    )
    assert item.completos()
    assert item.requer_aprovacao is False
