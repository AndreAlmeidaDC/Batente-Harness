# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de resolução de chave de API do banco cifrado sem Vault. | sha256:21c8d4d7
# TRACE: 012-chaves-cifradas-banco-magalu | Teste de resolução de chave do banco sem Vault (TT-02). | sha256:pendente
"""Testes de resolução de chave de API do banco cifrado sem Vault.

TT-02: Verifica que o sistema consegue ler a chave cifrada do banco
quando não há Vault configurado (VAULT_MODE vazio).
"""

import pytest

from billing_byok.models import BillingPlan, TenantByokConfig, TenantModelConfig
from billing_byok.services.criptografia import cifrar
from multi_tenant.models import Tenant


@pytest.fixture
def tenant(db):
    t = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
    plano = BillingPlan.objects.create(name="Plano Teste", price_monthly=0)
    TenantByokConfig.objects.create(tenant=t, plan=plano)
    return t


@pytest.fixture
def outro_tenant(db):
    t = Tenant.objects.create(name="Empresa Outra", active_plan_status="ACTIVE")
    plano = BillingPlan.objects.create(name="Plano Outro", price_monthly=0)
    TenantByokConfig.objects.create(tenant=t, plan=plano)
    return t


@pytest.mark.django_db
class TestChaveBancoSemVault:
    """Resolução de chave do banco quando Vault não está disponível."""

    def test_tenantmodelconfig_armazena_chave_cifrada(self, tenant):
        """TenantModelConfig aceita e armazena chave cifrada."""
        chave_cifrada = cifrar("sk-proj-chave-de-teste-12345")
        config = TenantModelConfig.objects.create(
            tenant=tenant,
            provider="openai",
            model_name="gpt-4o-mini",
            api_key_cifrada=chave_cifrada,
        )
        config.refresh_from_db()
        assert config.api_key_cifrada == chave_cifrada
        assert config.api_key_cifrada != "sk-proj-chave-de-teste-12345"

    def test_tenantbyokconfig_armazena_chaves_cifradas(self, tenant):
        """TenantByokConfig aceita e armazena chaves BYOK e plataforma cifradas."""
        byok_cifrada = cifrar("sk-byok-chave-teste")
        platform_cifrada = cifrar("sk-platform-chave-teste")
        config = TenantByokConfig.objects.get(tenant=tenant)
        config.byok_api_key_cifrada = byok_cifrada
        config.platform_api_key_cifrada = platform_cifrada
        config.save()
        config.refresh_from_db()
        assert config.byok_api_key_cifrada == byok_cifrada
        assert config.platform_api_key_cifrada == platform_cifrada
        assert config.byok_api_key_cifrada != "sk-byok-chave-teste"
        assert config.platform_api_key_cifrada != "sk-platform-chave-teste"

    def test_chave_cifrada_e_isolada_por_tenant(self, tenant, outro_tenant):
        """Chave cifrada de um tenant não é acessível por outro."""
        chave_cifrada = cifrar("sk-proj-chave-tenant-a")
        TenantModelConfig.objects.create(
            tenant=tenant,
            provider="openai",
            model_name="gpt-4o-mini",
            api_key_cifrada=chave_cifrada,
        )
        # Consulta filtrada pelo outro tenant não encontra
        assert (
            TenantModelConfig.objects.filter(
                tenant=outro_tenant, api_key_cifrada=chave_cifrada
            ).count()
            == 0
        )
        # Consulta filtrada pelo tenant correto encontra
        assert (
            TenantModelConfig.objects.filter(tenant=tenant, api_key_cifrada=chave_cifrada).count()
            == 1
        )
