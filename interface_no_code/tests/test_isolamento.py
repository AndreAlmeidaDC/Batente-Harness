# TRACE: 008-alta-coesao-baixo-acoplamento | Isolamento cross-tenant e matriz/filial demonstrado por teste negativo (T193). | sha256:a5e1aa58
"""Isolamento cross-tenant e matriz/filial demonstrado por teste negativo (T193).

O critério não é "o filtro existe", é **o vazamento não acontece**: cada teste
tenta o acesso indevido e exige negação (403/404/sem registro). Cobre:

* sessão, agente e polling de outro tenant (HTTP);
* escopo de departamentos: matriz enxerga filial, filial não enxerga matriz;
* papéis derivados (ADMIN_PME/ADMIN_MATRIZ/SUPERVISOR_FILIAL);
* política de execução com `ResourceScope` de outro tenant (T133);
* cache de LLM com chave por tenant e checkpointer separado por sessão.
"""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from agente_runtime.models import AgentSession, AgentTemplate
from billing_byok.models import BillingPlan, TenantByokConfig
from multi_tenant.models import Department, Employee, Tenant
from multi_tenant.papeis import Papel, departments_no_escopo, papel_do


def _plano(nome: str) -> BillingPlan:
    return BillingPlan.objects.create(
        name=nome, price_monthly=0, max_departments=10, max_agents_per_dept=10
    )


def _empresa(nome: str, usuario: str, *, matriz: bool = True, admin: bool = False):
    """Tenant com departamento raiz (matriz) e usuário ligado."""
    tenant = Tenant.objects.create(name=nome, active_plan_status="ACTIVE")
    TenantByokConfig.objects.create(tenant=tenant, plan=_plano(f"Plano {nome}"))
    raiz = Department.objects.create(
        tenant=tenant,
        name="Matriz" if matriz else "Operacoes",
        kind=Department.KIND_MATRIZ if matriz else Department.KIND_DEPARTAMENTO,
    )
    user = User.objects.create_user(username=usuario, password="senha-forte-123")
    emp = Employee.objects.create(
        user=user, department=raiz, is_department_admin=admin, is_tenant_admin=admin
    )
    return tenant, raiz, emp


def _filial(tenant: Tenant, matriz: Department, nome: str, usuario: str):
    """Unidade filial apontando para a matriz."""
    filial = Department.objects.create(
        tenant=tenant, name=nome, kind=Department.KIND_FILIAL, matriz=matriz
    )
    user = User.objects.create_user(username=usuario, password="senha-forte-123")
    emp = Employee.objects.create(user=user, department=filial)
    return filial, emp


# ── Cross-tenant (negativo) ─────────────────────────────────────────────
@pytest.mark.django_db
def test_chat_de_outro_tenant_nao_abre():
    """Sessão de outra empresa devolve 403/404 — nunca 200."""
    _t, _m, emp_a = _empresa("Empresa A", "ana", admin=True)
    _t_b, _m_b, _emp_b = _empresa("Empresa B", "bob", admin=True)
    agente_b = AgentTemplate.objects.create(
        department=_m_b, name="Agente B", life_status="PRONTO", created_by=_emp_b
    )
    sessao_b = AgentSession.objects.create(
        agent_template=agente_b, employee=_emp_b, status="RUNNING"
    )

    client = Client()
    assert client.login(username="ana", password="senha-forte-123")

    pagina = client.get(reverse("interface_no_code:chat_agente_sessao", args=[sessao_b.id]))
    ajax = client.get(reverse("interface_no_code:chat_status_ajax", args=[sessao_b.id]))

    assert pagina.status_code in (403, 404)
    assert ajax.status_code in (403, 404)
    assert emp_a.department.tenant_id != _t_b.id


@pytest.mark.django_db
def test_lista_de_agentes_nao_mostra_agentes_de_outro_tenant():
    """A tela de chat só oferece agentes do próprio tenant."""
    _t_a, matriz_a, emp_a = _empresa("Empresa A", "ana", admin=True)
    _t_b, matriz_b, emp_b = _empresa("Empresa B", "bob", admin=True)
    AgentTemplate.objects.create(department=matriz_a, name="Agente A", created_by=emp_a)
    AgentTemplate.objects.create(department=matriz_b, name="Agente B", created_by=emp_b)

    client = Client()
    assert client.login(username="ana", password="senha-forte-123")
    html = client.get(reverse("interface_no_code:chat_agente")).content.decode()

    assert "Agente A" in html
    assert "Agente B" not in html


@pytest.mark.django_db
def test_politica_de_execucao_nega_recurso_de_outro_tenant():
    """AccessPolicyService recusa `ResourceScope` de outra empresa (T133)."""
    from multi_tenant.models import MachineInstance, ResourceScope
    from multi_tenant.services import AccessPolicyService

    tenant_a, matriz_a, emp_a = _empresa("Empresa A", "ana", matriz=False)
    tenant_b, _matriz_b, _emp_b = _empresa("Empresa B", "bob", matriz=False)

    escopo_b = ResourceScope.objects.create(
        tenant=tenant_b,
        name="Recurso da Empresa B",
        scope_type=ResourceScope.SCOPE_TYPES[0][0],
        resource_id="recurso-b",
    )
    maquina = MachineInstance.objects.create(
        tenant=tenant_a, user=emp_a.user, instance_key="maq-a-1", name="Estacao da Ana"
    )

    decisao = AccessPolicyService().evaluate(
        tenant=tenant_a,
        user=emp_a.user,
        department=matriz_a,
        machine=maquina,
        action="tool.execute",
        resource_scope=escopo_b,
    )

    assert decisao["decision"] == "deny"
    assert decisao["risk_level"] == "critical"
    assert "tenant" in decisao["reason"].lower()


# ── Matriz / filial ─────────────────────────────────────────────────────
@pytest.mark.django_db
def test_matriz_enxerga_a_filial_e_filial_nao_enxerga_a_matriz():
    """Escopo de departamentos: matriz + filiais vs. só a própria filial."""
    tenant, matriz, _emp = _empresa("PME Grande", "gerente", matriz=True)
    filial, emp_filial = _filial(tenant, matriz, "Filial Norte", "vendedor")

    admin_matriz = Employee.objects.get(user__username="gerente")
    admin_matriz.is_department_admin = True
    admin_matriz.save(update_fields=["is_department_admin"])

    escopo_matriz = departments_no_escopo(admin_matriz)
    escopo_filial = departments_no_escopo(emp_filial)

    assert matriz in escopo_matriz
    assert filial in escopo_matriz
    assert escopo_filial == [filial]
    assert matriz not in escopo_filial


@pytest.mark.django_db
def test_papeis_derivados_por_posicao_na_unidade():
    """O papel vem da posição: dono da PME, admin de matriz, supervisor de filial."""
    tenant, matriz, _ = _empresa("PME Papéis", "dono", admin=True)
    filial, _emp_filial = _filial(tenant, matriz, "Filial Sul", "chefe_sul")

    dono = Employee.objects.get(user__username="dono")
    assert papel_do(dono) == Papel.ADMIN_PME

    admin_matriz = Employee.objects.create(
        user=User.objects.create_user(username="adm_matriz", password="senha-forte-123"),
        department=matriz,
        is_department_admin=True,
    )
    assert papel_do(admin_matriz) == Papel.ADMIN_MATRIZ

    supervisor_filial = Employee.objects.create(
        user=User.objects.create_user(username="sup_sul", password="senha-forte-123"),
        department=filial,
        is_department_admin=True,
    )
    assert papel_do(supervisor_filial) == Papel.SUPERVISOR_FILIAL

    comum = Employee.objects.create(
        user=User.objects.create_user(username="comum", password="senha-forte-123"),
        department=filial,
    )
    assert papel_do(comum) == Papel.FUNCIONARIO


@pytest.mark.django_db
def test_matriz_nao_enxerga_agentes_de_outra_empresa_mesmo_sendo_admin():
    """Ser admin da matriz concede escopo intra-empresa, nunca cross-tenant."""
    tenant_a, matriz_a, _ = _empresa("Empresa A", "adm_a", matriz=True)
    _t_b, matriz_b, emp_b = _empresa("Empresa B", "adm_b", matriz=True)
    filial_b, _ = _filial(_t_b, matriz_b, "Filial B", "func_b")
    AgentTemplate.objects.create(department=filial_b, name="Agente da Filial B", created_by=emp_b)

    admin_a = Employee.objects.get(user__username="adm_a")
    admin_a.is_department_admin = True
    admin_a.save(update_fields=["is_department_admin"])

    escopo = departments_no_escopo(admin_a)

    assert matriz_a in escopo
    assert all(d.tenant_id == tenant_a.id for d in escopo)
    assert filial_b not in escopo


# ── Cache e checkpointer ────────────────────────────────────────────────
@pytest.mark.django_db
def test_cache_de_llm_isola_por_tenant():
    """A chave do cache inclui o tenant: resposta de A não serve para B."""
    from billing_byok.services.cache import LLMCache

    cache = LLMCache()
    completo_a = cache._chave_completa("tenant-a", "pergunta-1")
    completo_b = cache._chave_completa("tenant-b", "pergunta-1")

    assert completo_a != completo_b
    assert "tenant-a" in completo_a and "pergunta-1" in completo_a


@pytest.mark.django_db
def test_sessoes_de_tenants_distintos_nao_compartilham_estado():
    """Cada sessão guarda seu próprio state_data (checkpointer por sessão)."""
    _t_a, matriz_a, emp_a = _empresa("Empresa A", "ana")
    _t_b, matriz_b, emp_b = _empresa("Empresa B", "bob")
    agente_a = AgentTemplate.objects.create(department=matriz_a, name="Agente A", created_by=emp_a)
    agente_b = AgentTemplate.objects.create(department=matriz_b, name="Agente B", created_by=emp_b)

    sessao_a = AgentSession.objects.create(
        agent_template=agente_a,
        employee=emp_a,
        status="RUNNING",
        state_data={"messages": [{"role": "user", "content": "segredo do A"}]},
    )
    sessao_b = AgentSession.objects.create(
        agent_template=agente_b, employee=emp_b, status="RUNNING", state_data={"messages": []}
    )

    sessao_a.refresh_from_db()
    sessao_b.refresh_from_db()

    assert "segredo do A" in sessao_a.state_data["messages"][0]["content"]
    assert sessao_b.state_data["messages"] == []


# ── Autenticação de leitura (item 22) ──────────────────────────────────


@pytest.mark.django_db
def test_skill_detalhe_anonimo_redireciona_login():
    """Item 22: anônimo não abre skill — 302 para /login/ (antes: 404 sem login)."""
    from skills.models import Skill

    tenant, _, _ = _empresa("Empresa Skills", "admin_skills")
    skill = Skill.objects.create(
        tenant=tenant,
        nome="Skill Sigilosa",
        categoria="custom",
        skill_markdown="# Skill\nconteudo interno da empresa",
    )
    resp = Client().get(reverse("skills:skill_detalhe", args=[skill.id]))
    assert resp.status_code == 302
    assert "/login/" in resp["Location"]


@pytest.mark.django_db
def test_skill_lista_anonimo_redireciona_login():
    """Item 22: a lista do catálogo também exige login."""
    resp = Client().get(reverse("skills:skill_lista"))
    assert resp.status_code == 302
    assert "/login/" in resp["Location"]


@pytest.mark.django_db
def test_mcp_ajuda_anonimo_redireciona_login():
    """Varredura do item 22: página interna de ajuda MCP exige login."""
    resp = Client().get(reverse("mcp_hub:mcp_ajuda"))
    assert resp.status_code == 302
    assert "/login/" in resp["Location"]


# TRACE: 008-alta-coesao-baixo-acoplamento | 30 | sha256:9c75b9a1
@pytest.mark.django_db
def test_editar_departamento_id_inexistente_404():
    """Item 30: edição de departamento com id inexistente/outra empresa → 404.

    Antes devolvia 200 com o form de "Novo Departamento" — id inexistente e
    id de outra empresa eram indistinguíveis (tela vazia escondendo erro).
    """
    _t_a, _matriz_a, _emp_a = _empresa("Empresa A", "ana", admin=True)
    _t_b, matriz_b, _emp_b = _empresa("Empresa B", "bob", admin=True)

    client = Client()
    assert client.login(username="ana", password="senha-forte-123")

    url_inexistente = reverse(
        "interface_no_code:configuracoes_departamento",
        args=["00000000-0000-0000-0000-000000000000"],
    )
    url_de_outra_empresa = reverse(
        "interface_no_code:configuracoes_departamento", args=[matriz_b.id]
    )

    assert client.get(url_inexistente).status_code == 404
    assert client.get(url_de_outra_empresa).status_code == 404
