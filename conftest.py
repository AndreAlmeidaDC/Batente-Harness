# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração pytest do projeto. | sha256:3cf751a0
"""Configuração pytest do projeto."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pytest
from django.test import override_settings

if TYPE_CHECKING:
    from django.contrib.auth.models import User
    from django.test import Client

    from multi_tenant.models import Department, Tenant


@dataclass(frozen=True)
class EmpresaIsolamento:
    """Empresa espelhada para testes de isolamento (item 31)."""

    tenant: Tenant
    departamento: Department
    usuario: User
    cliente: Client


@dataclass(frozen=True)
class DuasEmpresas:
    """Par de empresas A e B — acesso de A a objeto de B deve ser negado."""

    a: EmpresaIsolamento
    b: EmpresaIsolamento


@pytest.fixture
def duas_empresas(db) -> DuasEmpresas:
    """Duas empresas espelhadas com supervisores logados (item 31).

    Toda rota com ``<id>`` deve negar o acesso da empresa A ao objeto da
    empresa B com 404 (objeto fora do escopo) ou 403 (negado antes).

    Returns:
        DuasEmpresas com clientes já autenticados como supervisor.
    """
    from django.contrib.auth.models import User
    from django.test import Client

    from billing_byok.models import BillingPlan, TenantByokConfig
    from multi_tenant.models import Department, Employee, Tenant

    plano = BillingPlan.objects.create(
        name="Plano Isolamento",
        price_monthly=0,
        max_departments=10,
        max_agents_per_dept=10,
    )

    def _empresa(nome: str, usuario: str) -> EmpresaIsolamento:
        tenant = Tenant.objects.create(name=nome, active_plan_status="ACTIVE")
        TenantByokConfig.objects.create(tenant=tenant, plan=plano)
        raiz = Department.objects.create(
            tenant=tenant,
            name="Matriz",
            kind=Department.KIND_MATRIZ,
        )
        user = User.objects.create_user(username=usuario, password="senha-forte-123")
        Employee.objects.create(
            user=user,
            department=raiz,
            is_department_admin=True,
        )
        cliente = Client()
        assert cliente.login(username=usuario, password="senha-forte-123")
        return EmpresaIsolamento(
            tenant=tenant,
            departamento=raiz,
            usuario=user,
            cliente=cliente,
        )

    return DuasEmpresas(
        a=_empresa("Empresa A", "isolamento_a"),
        b=_empresa("Empresa B", "isolamento_b"),
    )


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Semeia um superuser após as migrations (sessão).

    Sem superuser, o ``SetupPrimeiroAcessoMiddleware`` redireciona toda a
    suíte para ``/super-admin/primeiro-acesso/`` — falso-positivo em massa
    em qualquer teste que use ``Client``.
    """
    from django.contrib.auth import get_user_model

    with django_db_blocker.unblock():
        usuario = get_user_model()
        if not usuario.objects.filter(is_superuser=True).exists():
            usuario.objects.create_superuser(
                username="pytest_superuser",
                email="",
                password="pytest-super-123",
            )
    yield django_db_setup


@pytest.fixture(autouse=True)
def _seed_superuser_por_teste(request, django_db_setup, django_db_blocker):
    """Reaplica o superuser antes de cada teste com banco.

    ``@pytest.mark.django_db(transaction=True)`` faz flush ao final do
    teste anterior, apagando o superuser da seed de sessão — e o
    ``SetupPrimeiroAcessoMiddleware`` então redireciona para
    ``/super-admin/primeiro-acesso/``. Semeia de novo no setup (após o
    flush do teste anterior) para casos transactional.
    """
    if request.node.get_closest_marker("django_db") is None:
        return

    from django.contrib.auth import get_user_model

    with django_db_blocker.unblock():
        usuario = get_user_model()
        if not usuario.objects.filter(is_superuser=True).exists():
            usuario.objects.create_superuser(
                username="pytest_superuser",
                email="",
                password="pytest-super-123",
            )


@pytest.fixture
def politica_liberada(db):
    """Factory de política ativa liberando provedor LLM e tools.

    O runtime é fail-closed: sem política ativa, o ``AgenteNode`` bloqueia
    o LLM e o ``FerramentaNode`` bloqueia tools. Testes de integração do
    grafo usam esta fixture para exercitar o caminho feliz::

        def meu_teste(db, tenant, politica_liberada):
            politica_liberada(tenant)
    """
    from interface_no_code.models import PoliticaIA

    def _criar(tenant, **kwargs) -> PoliticaIA:
        dados: dict = {
            "versao": 1,
            "ativo": True,
            "provedores_permitidos": "openai,anthropic,deepseek",
            "categorias_tools_permitidas": "leitura,escrita",
            "tools_proibidas": "",
            "rede_externa_permitida": True,
        }
        dados.update(kwargs)
        return PoliticaIA.objects.create(tenant=tenant, **dados)

    return _criar


@pytest.fixture(scope="session", autouse=True)
def _politica_ia_padrao_em_testes(django_db_setup):
    """Publica uma política de IA para todo tenant criado nos testes.

    O ``PoliticaIAGateMiddleware`` exige política publicada antes de liberar
    a interface; sem isto, todo teste que usa ``Client`` seria redirecionado
    para ``/politica-ia/`` (falso-positivo em massa, como o seed de superuser
    do setup). Testes que precisam de política específica publicam a deles
    (o ``save()`` desativa esta automaticamente) ou apagam esta.
    """
    from django.db.models.signals import post_save

    from interface_no_code.models import PoliticaIA
    from multi_tenant.models import Tenant

    def _publicar_padrao(sender, instance, **kwargs):
        if not PoliticaIA.objects.filter(tenant=instance, ativo=True).exists():
            PoliticaIA.objects.create(tenant=instance, versao=1, ativo=True)

    post_save.connect(_publicar_padrao, sender=Tenant)
    yield
    post_save.disconnect(_publicar_padrao, sender=Tenant)


@pytest.fixture(autouse=True)
def checkpointer_temporario(tmp_path):
    """Isola o checkpointer do LangGraph em um arquivo SQLite por teste."""
    from agente_runtime.grafo import checkpointer

    checkpointer._CACHE.pop("checkpointer", None)
    with override_settings(LANGGRAPH_CHECKPOINTER_SQLITE=str(tmp_path / "langgraph.sqlite3")):
        yield
    checkpointer._CACHE.pop("checkpointer", None)
