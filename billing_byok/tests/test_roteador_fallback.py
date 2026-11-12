# TRACE: 008-alta-coesao-baixo-acoplamento | Fallback do roteador não reusa chave BYOK do provedor errado (item 4). | sha256:cf098f9e
"""Fallback do roteador não reusa chave BYOK do provedor errado (item 4).

Quando o BYOK está desligado (ou sem provedor), o provedor cai no padrão
do harness e a chave deve vir só de ``platform_api_key_vault_ref`` — nunca
de ``byok_api_key_vault_ref``, que pode ser a chave de outro provedor.
"""

from __future__ import annotations

import pytest
from django.conf import settings

from billing_byok.models import BillingPlan, TenantByokConfig
from billing_byok.services.roteador import RoteadorLLM, RoteamentoError
from multi_tenant.models import Tenant


@pytest.fixture
def tenant(db) -> Tenant:
    return Tenant.objects.create(name="Empresa Roteador")


def _byok(tenant: Tenant, **kwargs) -> TenantByokConfig:
    plano = BillingPlan.objects.create(name="Plano Roteador", price_monthly=0)
    dados = {
        "tenant": tenant,
        "plan": plano,
        "byok_enabled": False,
        "byok_provider": "deepseek",
        "byok_api_key_vault_ref": f"{tenant.id}:deepseek:chave-deepseek",
        "platform_api_key_vault_ref": "",
    }
    dados.update(kwargs)
    return TenantByokConfig.objects.create(**dados)


def test_fallback_nao_reusa_chave_byok_do_provedor_errado(tenant: Tenant):
    """BYOK desligado → o provedor padrão só pode usar a chave da plataforma."""
    _byok(tenant, platform_api_key_vault_ref=f"{tenant.id}:platform:chave-plat")
    roteador = RoteadorLLM()
    provider, config = roteador.resolver_provedor(tenant.id)
    assert provider == getattr(settings, "HARNESS_DEFAULT_PROVIDER", "openai")
    ref = RoteadorLLM._extract_vault_ref(provider, config)
    assert ref == f"{tenant.id}:platform:chave-plat"


def test_fallback_sem_platform_levanta_erro_configurar_provedor(tenant: Tenant):
    """Sem platform ref no fallback → erro 'Configure um provedor de IA'."""
    _byok(tenant)
    roteador = RoteadorLLM()
    with pytest.raises(RoteamentoError) as exc:
        roteador.chamar(tenant.id, [{"role": "user", "content": "oi"}])
    assert "Configure um provedor de IA" in str(exc.value)


def test_byok_ativo_continua_usando_chave_do_provedor_byok(tenant: Tenant):
    """BYOK ativo usa a chave do provedor BYOK (regressão)."""
    config = _byok(tenant, byok_enabled=True, platform_api_key_vault_ref="")
    roteador = RoteadorLLM()
    provider, cfg = roteador.resolver_provedor(tenant.id)
    assert provider == "deepseek"
    ref = RoteadorLLM._extract_vault_ref(provider, cfg)
    assert ref == config.byok_api_key_vault_ref
