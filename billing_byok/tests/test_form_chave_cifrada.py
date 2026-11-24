# TRACE: 008-alta-coesao-baixo-acoplamento | Teste de salvamento de chave cifrada via ModeloLLMForm. | sha256:a4848d84
# TRACE: 012-chaves-cifradas-banco-magalu | Teste de ModeloLLMForm com chave cifrada (TT-05). | sha256:pendente
"""Teste de salvamento de chave cifrada via ModeloLLMForm.

TT-05: Verifica que o formulário de modelo LLM cifra a chave da API e
armazena em ``api_key_cifrada`` no banco, sem deixar texto claro.
"""

import pytest

from billing_byok.models import BillingPlan, TenantByokConfig, TenantModelConfig
from billing_byok.services.criptografia import cifrar, decifrar
from interface_no_code.forms import ModeloLLMForm
from multi_tenant.models import Tenant


@pytest.fixture
def tenant(db):
    t = Tenant.objects.create(name="Empresa Teste", active_plan_status="ACTIVE")
    plano = BillingPlan.objects.create(name="Plano Teste", price_monthly=0)
    TenantByokConfig.objects.create(tenant=t, plan=plano)
    return t


@pytest.mark.django_db
class TestModeloLLMFormChaveCifrada:
    """Salvamento de chave cifrada via formulário de modelo LLM."""

    def test_form_salva_chave_cifrada_no_banco(self, tenant):
        """Após salvar o formulário com chave, api_key_cifrada é preenchido."""
        form = ModeloLLMForm(
            data={
                "provider": "magalu",
                "model_name": "gemma-4-12b-it",
                "api_key": "sk-magalu-chave-teste-12345",
                "api_base_url": "",
                "is_active": True,
            },
            tenant=tenant,
        )
        assert form.is_valid(), form.errors
        config = form.save()
        config.refresh_from_db()
        # A chave cifrada deve estar no banco
        assert config.api_key_cifrada != ""
        assert config.api_key_cifrada != "sk-magalu-chave-teste-12345"
        # A chave cifrada deve decifrar para o valor original
        assert decifrar(config.api_key_cifrada) == "sk-magalu-chave-teste-12345"

    def test_form_nao_deixa_chave_em_texto_claro(self, tenant):
        """O banco nunca armazena a chave de API em texto claro."""
        form = ModeloLLMForm(
            data={
                "provider": "openai",
                "model_name": "gpt-4o-mini",
                "api_key": "sk-proj-chave-super-secreta-xyz",
                "api_base_url": "",
                "is_active": True,
            },
            tenant=tenant,
        )
        assert form.is_valid(), form.errors
        config = form.save()
        config.refresh_from_db()
        # O campo cifrado deve conter algo diferente do texto claro
        assert config.api_key_cifrada != "sk-proj-chave-super-secreta-xyz"
        # E deve ser possível decifrar de volta
        assert decifrar(config.api_key_cifrada) == "sk-proj-chave-super-secreta-xyz"

    def test_form_edicao_atualiza_chave_cifrada(self, tenant):
        """Na edição, a chave cifrada é atualizada quando uma nova é informada."""
        chave_antiga = cifrar("chave-antiga-123")
        config = TenantModelConfig.objects.create(
            tenant=tenant,
            provider="openai",
            model_name="gpt-4o-mini",
            api_key_cifrada=chave_antiga,
        )
        form = ModeloLLMForm(
            data={
                "provider": "openai",
                "model_name": "gpt-4o-mini",
                "api_key": "chave-nova-456",
                "api_base_url": "",
                "is_active": True,
            },
            tenant=tenant,
            instance=config,
        )
        assert form.is_valid(), form.errors
        config = form.save()
        config.refresh_from_db()
        assert decifrar(config.api_key_cifrada) == "chave-nova-456"
        assert decifrar(config.api_key_cifrada) != "chave-antiga-123"

    def test_form_edicao_sem_vault_ref_mantem_chave_cifrada(self, tenant):
        """Edição com chave só no banco (sem vault_ref) não exige reenvio."""
        chave_antiga = cifrar("chave-antiga-123")
        config = TenantModelConfig.objects.create(
            tenant=tenant,
            provider="openai",
            model_name="gpt-4o-mini",
            api_key_cifrada=chave_antiga,
            api_key_vault_ref="",
        )
        form = ModeloLLMForm(instance=config, tenant=tenant)
        assert form.fields["api_key"].required is False
        assert (
            form.fields["api_key"].widget.attrs.get("placeholder")
            == "Deixe em branco para manter a chave atual"
        )

        form_post = ModeloLLMForm(
            data={
                "provider": "openai",
                "model_name": "gpt-4o-mini",
                "api_key": "",
                "api_base_url": "",
                "is_active": True,
            },
            tenant=tenant,
            instance=config,
        )
        assert form_post.is_valid(), form_post.errors
        config = form_post.save()
        config.refresh_from_db()
        assert decifrar(config.api_key_cifrada) == "chave-antiga-123"
