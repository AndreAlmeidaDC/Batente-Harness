# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do orçamento e gasto mensal do tenant (T147). | sha256:d560c516
"""Testes do orçamento e gasto mensal do tenant (T147).

Cobre a soma por janela de mês, as regras de limite, a sincronização do
espelho `current_monthly_spend`, o gate de início de sessão e a task
diária. Nenhum teste roda nesta etapa — validação conjunta ao final.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from agente_runtime.auditoria.registro import registrar_custo
from agente_runtime.models import CustoRecurso
from billing_byok.models import BillingPlan, TenantByokConfig
from billing_byok.services.gatekeeper import Gatekeeper
from billing_byok.services.orcamento import (
    dentro_do_orcamento,
    gasto_mensal,
    sincronizar_gasto_mensal,
)
from multi_tenant.models import Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="PME Orcamento")


def _config(tenant, limite=None):
    plano = BillingPlan.objects.create(name="Plano Orc", price_monthly=0)
    return TenantByokConfig.objects.create(
        tenant=tenant,
        plan=plano,
        max_monthly_budget=limite,
    )


def _custo(tenant, valor, *, dias_atras: int = 0) -> CustoRecurso:
    registro = CustoRecurso.objects.create(
        tenant=tenant,
        momento="execucao",
        recurso="llm",
        provedor="openai",
        modelo="gpt-4o",
        quantidade=100,
        unidade="tokens",
        custo=Decimal(str(valor)),
    )
    if dias_atras:
        CustoRecurso.objects.filter(pk=registro.pk).update(
            created_at=timezone.now() - timedelta(days=dias_atras)
        )
    return registro


class TestGastoMensal:
    """Soma por janela de mês (rollover automático)."""

    def test_soma_apenas_o_mes_corrente(self, tenant):
        _custo(tenant, 10)
        _custo(tenant, 7, dias_atras=40)

        assert gasto_mensal(str(tenant.id)) == Decimal("10")

    def test_sem_custos_retorna_zero(self, tenant):
        assert gasto_mensal(str(tenant.id)) == Decimal("0")


class TestDentroDoOrcamento:
    """Regras de limite: sem config/sem limite, abaixo, igual, excedido."""

    def test_sem_config_e_sem_limite(self, tenant):
        assert dentro_do_orcamento(str(tenant.id)) is True

    def test_config_sem_limite(self, tenant):
        _config(tenant, limite=None)
        _custo(tenant, 999)
        assert dentro_do_orcamento(str(tenant.id)) is True

    def test_abaixo_e_igual_ao_limite(self, tenant):
        _config(tenant, limite=50)
        _custo(tenant, 10)
        assert dentro_do_orcamento(str(tenant.id)) is True

        CustoRecurso.objects.filter(tenant=tenant).update(custo=Decimal("50"))
        assert dentro_do_orcamento(str(tenant.id)) is True

    def test_acima_do_limite_e_bloqueado(self, tenant):
        _config(tenant, limite=50)
        _custo(tenant, 50.01)
        assert dentro_do_orcamento(str(tenant.id)) is False

    def test_limite_zero_bloqueia_qualquer_gasto(self, tenant):
        _config(tenant, limite=0)
        assert dentro_do_orcamento(str(tenant.id)) is True
        _custo(tenant, 0.01)
        assert dentro_do_orcamento(str(tenant.id)) is False


class TestSincronizacaoDoEspelho:
    """`current_monthly_spend` acompanha a soma real (2 casas)."""

    def test_sincroniza_coluna_com_a_soma(self, tenant):
        config = _config(tenant, limite=100)
        _custo(tenant, 12.3456)

        total = sincronizar_gasto_mensal(str(tenant.id))

        config.refresh_from_db()
        assert total == Decimal("12.35")
        assert config.current_monthly_spend == Decimal("12.35")

    def test_idempotente_quando_na_mudou(self, tenant):
        _config(tenant, limite=100)
        _custo(tenant, 3)
        primeiro = sincronizar_gasto_mensal(str(tenant.id))
        segundo = sincronizar_gasto_mensal(str(tenant.id))
        assert primeiro == segundo == Decimal("3.00")

    def test_registrar_custo_sincroniza_automaticamente(self, tenant):
        _config(tenant, limite=100)

        registrar_custo(
            tenant_id=str(tenant.id),
            momento="execucao",
            recurso="llm",
            provedor="openai",
            modelo="gpt-4o",
            quantidade=150,
            unidade="tokens",
            custo=5.5,
        )

        config = TenantByokConfig.objects.get(tenant=tenant)
        assert config.current_monthly_spend == Decimal("5.50")


class TestGatekeeper:
    """Bloqueio de início de sessão quando o orçamento foi excedido (T147)."""

    def test_tenant_ativo_sem_config_pode_iniciar(self, tenant):
        assert Gatekeeper.pode_iniciar_sessao(str(tenant.id)) is True

    def test_bloqueia_quando_gasto_excede_limite(self, tenant):
        _config(tenant, limite=10)
        _custo(tenant, 11)

        assert Gatekeeper.pode_iniciar_sessao(str(tenant.id)) is False

    def test_permite_quando_dentro_do_limite(self, tenant):
        _config(tenant, limite=10)
        _custo(tenant, 9)

        assert Gatekeeper.pode_iniciar_sessao(str(tenant.id)) is True

    def test_tenant_inativo_bloqueado(self, tenant):
        tenant.active_plan_status = "SUSPENSO"
        tenant.save(update_fields=["active_plan_status"])

        assert Gatekeeper.pode_iniciar_sessao(str(tenant.id)) is False

    def test_tenant_inexistente_bloqueado(self, db):
        import uuid

        assert Gatekeeper.pode_iniciar_sessao(str(uuid.uuid4())) is False


class TestTaskDiaria:
    """`sincronizar_gastos_mensais` cobre o rollover sem chamadas no mês novo."""

    def test_sincroniza_todos_os_tenants(self, tenant, db):
        from billing_byok.tasks import sincronizar_gastos_mensais

        outra = Tenant.objects.create(name="PME B")
        _config(tenant, limite=100)
        _config(outra, limite=100)
        _custo(tenant, 4)
        _custo(outra, 2)

        total = sincronizar_gastos_mensais()

        assert total == 2
        assert TenantByokConfig.objects.get(tenant=tenant).current_monthly_spend == Decimal("4.00")
        assert TenantByokConfig.objects.get(tenant=outra).current_monthly_spend == Decimal("2.00")
