# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do gate da Política de IA (''PoliticaIAGateMiddleware''). | sha256:1331ca44
# TRACE: politica-ia | Testes do gate da Política de IA na interface | sha256:pendente
"""Testes do gate da Política de IA (``PoliticaIAGateMiddleware``).

Enquanto o tenant não publica a política, a interface redireciona para o
canvas `/politica-ia/` (a política vira a página inicial); publicada, tudo
é liberado. Super admin sem tenant, anônimos e rotas de setup/login ficam
fora do gate.
"""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from interface_no_code.models import PoliticaIA
from multi_tenant.models import Department, Employee, GovernanceLevel, Tenant


@pytest.fixture
def empresa(db):
    """Tenant com usuário admin logado; o conftest publica a política padrão.

    Admin do tenant porque o canvas exige ``e_supervisor`` (quem publica a
    política é o admin, não o funcionário comum).
    """
    tenant = Tenant.objects.create(name="Empresa Gate", active_plan_status="ACTIVE")
    nivel = GovernanceLevel.objects.create(
        tenant=tenant, name="Operador", pode_criar_agentes=True, pode_executar_rotinas=True
    )
    dep = Department.objects.create(tenant=tenant, name="Comercial")
    user = User.objects.create_user(username="funcionario", password="senha-forte-123")
    Employee.objects.create(user=user, department=dep, governance_level=nivel, is_tenant_admin=True)
    return tenant, user


def _cliente(user) -> Client:
    client = Client()
    assert client.login(username=user.username, password="senha-forte-123")
    return client


def _sem_politica_publicada(tenant) -> None:
    """Simula tenant que ainda não concluiu a política."""
    PoliticaIA.objects.filter(tenant=tenant).delete()


def test_sem_politica_redireciona_para_o_canvas(empresa):
    """Sem política publicada, a home leva para o canvas (página inicial)."""
    tenant, user = empresa
    _sem_politica_publicada(tenant)

    resp = _cliente(user).get(reverse("interface_no_code:home"))

    assert resp.status_code == 302
    assert resp.url == reverse("interface_no_code:politica_ia_detalhe")


def test_canvas_fica_sempre_liberado(empresa):
    """O próprio canvas não pode ser bloqueado (senão não há como publicar)."""
    tenant, user = empresa
    _sem_politica_publicada(tenant)

    resp = _cliente(user).get(reverse("interface_no_code:politica_ia_detalhe"))

    assert resp.status_code == 200


def test_com_politica_publicada_a_interface_libera(empresa):
    """Política ativa (padrão do conftest) libera a home."""
    _tenant, user = empresa

    resp = _cliente(user).get(reverse("interface_no_code:home"))

    assert resp.status_code == 200


def test_publicar_libere_e_caia_na_home(empresa):
    """Publicar a política conclui o gate: redirect para a home, que abre."""
    tenant, user = empresa
    _sem_politica_publicada(tenant)
    client = _cliente(user)

    # Pré-condição: bloqueado.
    assert client.get(reverse("interface_no_code:home")).status_code == 302

    # Publica a política (como o faria o usuário no canvas).
    PoliticaIA.objects.create(tenant=tenant, versao=1, ativo=True)

    resp = client.get(reverse("interface_no_code:home"))
    assert resp.status_code == 200


def test_publicacao_via_post_libera_gate_e_retorna_a_trilha(empresa):
    """Publicar libera o gate e retorna ao canvas/trilha para avançar nas etapas."""
    tenant, user = empresa
    _sem_politica_publicada(tenant)
    client = _cliente(user)

    resp = client.post(
        reverse("interface_no_code:politica_ia_detalhe"),
        {"acao": "publicar", "ancora": "secao-publicacao"},
    )

    assert resp.status_code == 302
    assert resp.url == reverse("interface_no_code:politica_ia_detalhe")
    assert PoliticaIA.objects.filter(tenant=tenant, ativo=True).exists()
    # Gate liberado: interface acessível após publicação.
    assert client.get(reverse("interface_no_code:home")).status_code == 200


def test_anonimo_nao_passa_pelo_gate(empresa):
    """Sem login o gate não atua: o login_required manda para o login."""
    tenant, _user = empresa
    _sem_politica_publicada(tenant)

    resp = Client().get(reverse("interface_no_code:home"))

    assert resp.status_code == 302
    assert "/login/" in resp.url


def test_logout_liberado_sem_politica(empresa):
    """O usuário pode sair da plataforma mesmo sem política publicada."""
    tenant, user = empresa
    _sem_politica_publicada(tenant)

    resp = _cliente(user).get(reverse("logout"))

    assert resp.status_code == 302
    assert "/politica-ia/" not in resp.url


def test_superuser_sem_tenant_nao_e_bloqueado(db):
    """Super admin da plataforma (sem Employee/tenant) fica fora do gate."""
    User.objects.create_superuser(username="plataforma", password="senha-forte-123")
    client = Client()
    assert client.login(username="plataforma", password="senha-forte-123")

    resp = client.get(reverse("interface_no_code:home"))

    # Sem tenant a home responde 403 (erro_tenant), nunca o redirect do gate.
    assert resp.status_code == 403
