"""Testes da pagina de configuracoes consolidada.

Verifica que:
- Configuracoes renderiza
- BYOK config funciona
- Departamento CRUD funciona
"""

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from billing_byok.models import TenantByokConfig
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Teste")


@pytest.fixture
def department(tenant):
    return Department.objects.create(name="TI", tenant=tenant)


@pytest.fixture
def admin_client(department):
    client = Client()
    user = User.objects.create_user(username="config_admin", password="admin123", is_staff=True)
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


class TestConfiguracoes:
    """T080: Pagina de configuracoes deve renderizar."""

    def test_renderiza(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:configuracoes"))
        assert response.status_code == 200
        html = response.content.decode()
        assert "Configuracoes" in html
        assert "Modelos LLM" in html
        assert "Financeiro" not in html


class TestConfigByok:
    """Item 4: a única tela BYOK é a de Billing (a antiga só redireciona)."""

    def test_url_antiga_redireciona_para_tela_billing(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:configuracoes_byok"))
        assert response.status_code == 302
        assert response.url == reverse("interface_no_code:byok")

    def test_renderiza(self, admin_client, tenant):
        from billing_byok.models import BillingPlan

        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        TenantByokConfig.objects.create(tenant=tenant, plan=plan)
        response = admin_client.get(reverse("interface_no_code:byok"))
        assert response.status_code == 200

    def test_post(self, admin_client, tenant):
        from billing_byok.models import BillingPlan

        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        TenantByokConfig.objects.create(tenant=tenant, plan=plan)
        data = {"plan": plan.pk, "byok_api_key": "sk-test", "byok_model_name": "gpt-4o"}
        response = admin_client.post(reverse("interface_no_code:byok"), data)
        assert response.status_code == 302
        config = TenantByokConfig.objects.get(tenant=tenant)
        assert config.byok_model_name == "gpt-4o"


class TestConfigDepartamento:
    """T082: Departamento CRUD deve funcionar."""

    def test_novo_renderiza(self, admin_client):
        response = admin_client.get(reverse("interface_no_code:configuracoes_departamento_novo"))
        assert response.status_code == 200

    def test_novo_post(self, admin_client, tenant):
        data = {"nome": "Novo Depto"}
        response = admin_client.post(
            reverse("interface_no_code:configuracoes_departamento_novo"), data
        )
        assert response.status_code == 302
        assert Department.objects.filter(tenant=tenant, name="Novo Depto").exists()


class TestConfigByokSeguranca:
    """Itens 2 e 3: a chave nunca vai ao banco em texto puro nem ao HTML."""

    def test_post_byok_grava_vault_ref_nao_chave(self, admin_client, tenant):
        from billing_byok.models import BillingPlan
        from billing_byok.services.vault import obter_adaptador_vault

        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        TenantByokConfig.objects.create(tenant=tenant, plan=plan)
        vault = obter_adaptador_vault()

        response = admin_client.post(
            reverse("interface_no_code:byok"),
            {
                "plan": plan.pk,
                "byok_api_key": "sk-super-secreta",
                "platform_api_key": "plat-secreta-xyz",
                "byok_model_name": "gpt-4o",
            },
        )
        assert response.status_code == 302
        config = TenantByokConfig.objects.get(tenant=tenant)
        assert "sk-super-secreta" not in config.byok_api_key_vault_ref
        assert config.byok_api_key_vault_ref.startswith(f"{tenant.id}:byok:")
        assert vault.get_secret(config.byok_api_key_vault_ref) == "sk-super-secreta"
        assert "plat-secreta-xyz" not in config.platform_api_key_vault_ref
        assert vault.get_secret(config.platform_api_key_vault_ref) == "plat-secreta-xyz"
        vault.revoke_secret(config.byok_api_key_vault_ref)
        vault.revoke_secret(config.platform_api_key_vault_ref)

    def test_post_chave_vazia_mantem_vault_ref_atual(self, admin_client, tenant):
        from billing_byok.models import BillingPlan

        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        ref_atual = f"{tenant.id}:openai:abc123"
        config = TenantByokConfig.objects.create(
            tenant=tenant, plan=plan, byok_api_key_vault_ref=ref_atual
        )
        response = admin_client.post(
            reverse("interface_no_code:byok"),
            {
                "plan": plan.pk,
                "byok_api_key": "",
                "platform_api_key": "",
                "byok_model_name": "gpt-4o",
            },
        )
        assert response.status_code == 302
        config.refresh_from_db()
        assert config.byok_api_key_vault_ref == ref_atual

    def test_config_byok_nao_renderiza_valor_do_vault_ref(self, admin_client, tenant):
        from billing_byok.models import BillingPlan

        plan = BillingPlan.objects.create(name="Basico", price_monthly=0)
        ref = f"{tenant.id}:openai:abc123def456"
        TenantByokConfig.objects.create(tenant=tenant, plan=plan, byok_api_key_vault_ref=ref)

        response = admin_client.get(reverse("interface_no_code:byok"))
        assert response.status_code == 200
        html = response.content.decode()
        assert ref not in html
        assert "Configurada" in html  # estado sem expor o valor


def _payload_rag(**extra):
    payload = {
        "modelo_embeddings": "intfloat/multilingual-e5-large",
        "embedding_api_key": "",
        "chunk_modo": "caracteres",
        "chunk_tamanho": "2000",
        "chunk_overlap": "10",
        "chunk_overlap_tipo": "quantidade",
        "similaridade_minima": "0.5",
        "top_k_padrao": "20",
        "neo4j_habilitado": "1",
        "neo4j_uri": "neo4j://localhost:7687",
        "neo4j_username": "neo4j",
        "neo4j_password": "senha-teste",
    }
    payload.update(extra)
    return payload


class TestConfigRagNeo4j:
    """Item 8: habilitar Neo4j exige conectividade com a URI informada."""

    def test_habilitar_sem_conectividade_recusa_e_nao_salva(
        self, admin_client, tenant, monkeypatch
    ):
        from rag.models import TenantRagConfig

        monkeypatch.setattr(
            "interface_no_code.views_config.verificar_conexao_parametros",
            lambda uri, usuario, senha: "connection refused",
        )
        resp = admin_client.post(reverse("interface_no_code:configuracoes_rag"), _payload_rag())
        assert resp.status_code == 302
        assert resp.url == reverse("interface_no_code:configuracoes_rag")
        assert not TenantRagConfig.objects.filter(tenant=tenant).exists()

    def test_habilitar_com_conectividade_salva_ativado(self, admin_client, tenant, monkeypatch):
        from rag.models import TenantRagConfig

        monkeypatch.setattr(
            "interface_no_code.views_config.verificar_conexao_parametros",
            lambda uri, usuario, senha: None,
        )
        resp = admin_client.post(reverse("interface_no_code:configuracoes_rag"), _payload_rag())
        assert resp.status_code == 302
        assert resp.url == reverse("interface_no_code:configuracoes")
        cfg = TenantRagConfig.objects.get(tenant=tenant)
        assert cfg.neo4j_habilitado is True

    def test_desabilitado_nao_tenta_conectar(self, admin_client, tenant, monkeypatch):
        from rag.models import TenantRagConfig

        chamados = []

        def _registrar(uri, usuario, senha):
            chamados.append(uri)
            return "nao deveria ser chamado"

        monkeypatch.setattr(
            "interface_no_code.views_config.verificar_conexao_parametros", _registrar
        )
        resp = admin_client.post(
            reverse("interface_no_code:configuracoes_rag"),
            _payload_rag(neo4j_habilitado=""),
        )
        assert resp.url == reverse("interface_no_code:configuracoes")
        cfg = TenantRagConfig.objects.get(tenant=tenant)
        assert cfg.neo4j_habilitado is False
        assert chamados == []
