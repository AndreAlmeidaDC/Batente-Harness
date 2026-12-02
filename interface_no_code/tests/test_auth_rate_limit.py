# TRACE: 008-alta-coesao-baixo-acoplamento | Cadastro público nasce PENDING e login/registro têm limite de tentativas (item 23). | sha256:314cbded
"""Cadastro público nasce PENDING e login/registro têm limite de tentativas (item 23).

Cobre as garantias da auditoria 2.0: empresa criada pelo cadastro sai com
``active_plan_status="PENDING"`` (gatekeeper bloqueia sessão até ativação) e
o throttle por IP responde 429 após 5 falhas em 5 minutos, sem dependência
externa (contador em cache, limpo a cada teste).
"""

import pytest
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import Client
from django.urls import reverse

from billing_byok.models import BillingPlan
from multi_tenant.models import Tenant


@pytest.fixture(autouse=True)
def _zera_throttle():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def plano(db):
    return BillingPlan.objects.create(name="Plano Pro", price_monthly=199.00)


def _dados_registro(plano, **alteracoes):
    dados = {
        "nome_empresa": "Empresa Rate",
        "nome_departamento": "Geral",
        "plano": str(plano.id),
        "username": "admin_rate",
        "nome_completo": "Admin Rate",
        "email": "rate@empresa.com",
        "senha": "segredo123",
        "confirmar_senha": "segredo123",
    }
    dados.update(alteracoes)
    return dados


def test_registro_nasce_com_status_pendente(db, plano):
    """Item 23: cadastro público não sai com plano ativo (sem pagamento)."""
    client = Client()
    resp = client.post(reverse("interface_no_code:registro"), _dados_registro(plano))

    assert resp.status_code == 302
    tenant = Tenant.objects.get(name="Empresa Rate")
    assert tenant.active_plan_status == Tenant.PENDING
    assert tenant.is_active() is False


def test_login_bloqueado_apos_tentativas(db):
    """Item 23: 5 falhas de login por IP em 5 min → 429 na sexta."""
    User.objects.create_user(username="vitima", password="senha-certa")
    client = Client()

    for _ in range(5):
        resp = client.post(reverse("login"), {"username": "vitima", "password": "errada"})
        assert resp.status_code == 200  # form inválido, re-renderiza

    resp = client.post(reverse("login"), {"username": "vitima", "password": "errada"})
    assert resp.status_code == 429


def test_login_valido_funciona_mesmo_com_falhas_previas(db):
    """O limite corta falhas, não o acerto legítimo."""
    User.objects.create_user(username="dono", password="senha-certa")
    client = Client()
    for _ in range(5):
        client.post(reverse("login"), {"username": "dono", "password": "errada"})

    resp = client.post(reverse("login"), {"username": "dono", "password": "senha-certa"})
    assert resp.status_code == 302


def test_login_valido_zera_contador(db):
    User.objects.create_user(username="quase", password="senha-certa")
    client = Client()
    for _ in range(5):
        client.post(reverse("login"), {"username": "quase", "password": "errada"})
    client.post(reverse("login"), {"username": "quase", "password": "senha-certa"})

    # contador zerado no sucesso: mais 5 falhas cabem de novo
    for _ in range(5):
        resp = client.post(reverse("login"), {"username": "quase", "password": "errada"})
        assert resp.status_code == 200


def test_registro_bloqueado_apos_tentativas(db, plano):
    """Item 23: POSTs de cadastro também são limitados por IP."""
    client = Client()
    dados = _dados_registro(plano, confirmar_senha="divergente")  # nunca cria

    for _ in range(5):
        resp = client.post(reverse("interface_no_code:registro"), dados)
        assert resp.status_code == 200

    resp = client.post(reverse("interface_no_code:registro"), dados)
    assert resp.status_code == 429
    assert not Tenant.objects.filter(name="Empresa Rate").exists()
