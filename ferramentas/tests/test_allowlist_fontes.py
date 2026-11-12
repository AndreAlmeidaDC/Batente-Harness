# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da T131: allowlist e gate uniformes para todas as fontes. | sha256:6d6495da
"""Testes da T131: allowlist e gate uniformes para todas as fontes.

Cobre: predicado unico ``ferramenta_permitida``, recheck de allowlist na
execucao (``ToolBus.executar``), bind de REST/plugins pela mesma regra,
gate de aprovacao cobrindo fontes dinamicas (REST/plugins) e fail-closed
quando o catalogo nao pode ser consultado.
"""

import pytest
from django.contrib.auth.models import User
from pydantic import BaseModel

from agente_runtime.grafo.react_loop_helpers import _requer_aprovacao
from agente_runtime.models import AgentSession, AgentTemplate
from ferramentas import toolbus
from ferramentas.models import RestToolConfig
from ferramentas.toolbus import ToolEspec, ferramenta_permitida
from multi_tenant.models import Department, Employee, Tenant

from agente_runtime.ferramentas import montar_tools


class _Esquema(BaseModel):
    """Schema vazio para specs fake de teste."""


def _fake(**kwargs):
    return {"ok": True}


@pytest.fixture
def ambiente(db):
    tenant = Tenant.objects.create(name="Allowlist T131", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="Operacoes")
    user = User.objects.create_user(username="allow_t131", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente T131",
        tool_allowlist=[],
    )
    sessao = AgentSession.objects.create(agent_template=agente, employee=emp, status="RUNNING")
    return {
        "tenant": tenant,
        "dept": dept,
        "emp": emp,
        "agente": agente,
        "sessao": sessao,
    }


def _espec(nome: str) -> ToolEspec:
    return ToolEspec(
        nome=nome,
        descricao="spec fake para T131",
        esquema=_Esquema,
        funcao=_fake,
        categoria="rest",
        escopo=("tenant",),
    )


# -- predicado unico ----------------------------------------------------------


def test_ferramenta_permitida_regra_unica():
    # HARNESS sempre passa
    assert ferramenta_permitida("analise_sql", []) is True
    assert ferramenta_permitida("analise_sql", None) is True
    # fonte dinamica: so com allowlist
    assert ferramenta_permitida("rest_api_leitura", []) is False
    assert ferramenta_permitida("rest_api_leitura", ["rest_api_leitura"]) is True
    assert ferramenta_permitida("rest_api_leitura", ["outro"]) is False
    # nome nao listado com allowlist nao-vazia
    assert ferramenta_permitida("qualquer_coisa", ["rest_api_leitura"]) is False


def test_permitidas_do_bus_usa_regra_unica():
    bus = toolbus.ToolBus({})
    so_harness = {t.nome for t in bus.permitidas([])}
    assert so_harness == set(toolbus.HARNESS_TOOLS) & set(toolbus.nomes_disponiveis())

    extra = next(n for n in toolbus.nomes_disponiveis() if n not in toolbus.HARNESS_TOOLS)
    assert extra in {t.nome for t in bus.permitidas([extra])}
    assert extra not in {t.nome for t in bus.permitidas([])}


# -- recheck na execucao ------------------------------------------------------


def test_executar_recheca_allowlist_no_contexto():
    spec = _espec("rest_fantasma")
    bus = toolbus.ToolBus({"tool_allowlist": []})
    res = bus.executar(spec, {})
    assert "fora da allowlist" in res["erro"]


def test_executar_com_allowlist_e_sem_chave_executa():
    spec = _espec("rest_fantasma")
    # chave presente e nome listado => executa
    com_chave = toolbus.ToolBus({"tool_allowlist": ["rest_fantasma"]})
    assert com_chave.executar(spec, {}) == {"ok": True}
    # chave ausente => compat com testes legados que nao injetam allowlist
    sem_chave = toolbus.ToolBus({})
    assert sem_chave.executar(spec, {}) == {"ok": True}


# -- bind de REST e plugins ---------------------------------------------------


def test_montar_tools_rest_respeita_allowlist(ambiente):
    RestToolConfig.objects.create(
        tenant=ambiente["tenant"],
        nome="API Leitura",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
    )
    ctx = {"tenant_id": str(ambiente["tenant"].id)}

    # allowlist vazia => apenas HARNESS (REST fora)
    amb = ambiente["agente"]
    amb.tool_allowlist = []
    nomes = {t.name for t in montar_tools(amb, ctx)}
    assert "rest_api_leitura" not in nomes
    assert "analise_sql" in nomes

    # allowlist com a tool => vinculada
    amb.tool_allowlist = ["rest_api_leitura"]
    nomes2 = {t.name for t in montar_tools(amb, ctx)}
    assert "rest_api_leitura" in nomes2


def test_montar_tools_rest_de_outro_tenant_nao_vincula(ambiente, db):
    RestToolConfig.objects.create(
        tenant=ambiente["tenant"],
        nome="API Leitura",
        method="GET",
        url="https://httpbin.org/get",
        auth_type="none",
    )
    outro = Tenant.objects.create(name="Outra PME T131", active_plan_status="ACTIVE")
    amb = ambiente["agente"]
    amb.tool_allowlist = ["rest_api_leitura"]
    ctx = {"tenant_id": str(outro.id)}
    nomes = {t.name for t in montar_tools(amb, ctx)}
    assert "rest_api_leitura" not in nomes


def test_montar_tools_plugin_respeita_allowlist(ambiente, monkeypatch):
    def _fake_specs(agente, contexto):
        return [_espec("plugin_demo_calc")]

    monkeypatch.setattr("ferramentas.catalogo.specs_plugins", _fake_specs)
    ctx = {"tenant_id": str(ambiente["tenant"].id)}
    amb = ambiente["agente"]

    amb.tool_allowlist = []
    nomes = {t.name for t in montar_tools(amb, ctx)}
    assert "plugin_demo_calc" not in nomes

    amb.tool_allowlist = ["plugin_demo_calc"]
    nomes2 = {t.name for t in montar_tools(amb, ctx)}
    assert "plugin_demo_calc" in nomes2


# -- gate de aprovacao cobre fontes dinamicas ---------------------------------


def test_gate_requer_aprovacao_fonte_dinamica(ambiente):
    RestToolConfig.objects.create(
        tenant=ambiente["tenant"],
        nome="API Escrita",
        method="POST",
        url="https://httpbin.org/post",
        auth_type="none",
        requer_aprovacao=True,
    )
    estado = {"session_id": str(ambiente["sessao"].pk)}

    # fonte dinamica com requer_aprovacao=True => gate exige aprovacao
    assert _requer_aprovacao("rest_api_escrita", estado) is True
    # fonte dinamica sem config => nao exigida
    assert _requer_aprovacao("rest_api_inexistente", estado) is False
    # registry rapido (sem estado)
    assert _requer_aprovacao("comm_skill") is True
    assert _requer_aprovacao("nao_existe") is False


def test_gate_fail_closed_quando_catalogo_falha(ambiente, monkeypatch):
    def _boom(template):
        raise RuntimeError("banco indisponivel")

    monkeypatch.setattr("ferramentas.catalogo.catalogo_agente", _boom)
    estado = {"session_id": str(ambiente["sessao"].pk)}
    # sem catalogo nao ha como afirmar "seguro" => exige aprovacao
    assert _requer_aprovacao("rest_api_escrita", estado) is True


def test_gate_sem_estado_nao_mata_fonte_dinamica():
    # sem estado nao ha como resolver a fonte => nao exige (nao executavel
    # de qualquer forma: bind ja filtrou pela allowlist)
    assert _requer_aprovacao("rest_api_escrita") is False
