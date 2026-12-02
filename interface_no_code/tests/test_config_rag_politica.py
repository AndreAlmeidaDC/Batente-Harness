# TRACE: 008-alta-coesao-baixo-acoplamento | Configuração RAG: política corporativa efetiva e modelo Gemini (T022). | sha256:194e547d
"""Configuração RAG: política corporativa efetiva e modelo Gemini (T022).

A tela do tenant não pode contornar a política corporativa de
processamento externo (RN-02/data-delta): Gemini só é selecionável com
decisão positiva, a política vigente fica visível ao operador e modelos
fora da política aparecem bloqueados.
"""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from multi_tenant.models import Department, Employee, Tenant
from rag.models import PoliticaProcessamentoExterno, TenantRagConfig

MODELO_GEMINI = "api_google"
MODELO_OPENAI = "api_openai"
MODELO_LOCAL = "intfloat/multilingual-e5-large"


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Config RAG")


@pytest.fixture
def admin_client(tenant):
    departamento = Department.objects.create(name="TI", tenant=tenant)
    user = User.objects.create_user(username="rag_admin", password="admin123", is_staff=True)
    Employee.objects.create(user=user, department=departamento, is_tenant_admin=True)
    client = Client()
    client.force_login(user)
    return client


def _url() -> str:
    return reverse("interface_no_code:configuracoes_rag")


def _corpo(**extras) -> dict:
    corpo = {
        "modelo_embeddings": MODELO_GEMINI,
        "embedding_api_key": "chave-gemini-123",
        "chunk_modo": "caracteres",
        "chunk_tamanho": "5000",
        "chunk_overlap": "10",
        "chunk_overlap_tipo": "percentual",
        "similaridade_minima": "0.500",
        "top_k_padrao": "20",
    }
    corpo.update(extras)
    return corpo


class TestPoliticaEfetivaNaTela:
    """O operador vê a política vigente e quais modelos ela permite."""

    def test_sem_politica_modelos_de_api_ficam_bloqueados(self, admin_client):
        response = admin_client.get(_url())

        assert response.status_code == 200
        assert response.context["politica"] is None
        bloqueados = response.context["modelos_bloqueados"]
        assert MODELO_GEMINI in bloqueados
        assert MODELO_OPENAI in bloqueados
        assert MODELO_LOCAL not in bloqueados
        assert "Politica de processamento externo" in response.content.decode()

    def test_politica_libera_gemini_e_mantem_os_demais_bloqueados(self, admin_client):
        PoliticaProcessamentoExterno.objects.create(
            habilitado=True, provedores_autorizados="gemini"
        )

        response = admin_client.get(_url())

        bloqueados = response.context["modelos_bloqueados"]
        assert MODELO_GEMINI not in bloqueados
        assert MODELO_OPENAI in bloqueados

    def test_politica_negada_fica_visivel_e_nao_libera_gemini(self, admin_client):
        PoliticaProcessamentoExterno.objects.create(
            habilitado=False, provedores_autorizados="gemini"
        )

        response = admin_client.get(_url())

        politica = response.context["politica"]
        assert politica is not None and politica.habilitado is False
        assert MODELO_GEMINI in response.context["modelos_bloqueados"]


class TestGeminiNaoSobrepoePolitica:
    """Configuração de tenant é inferior à decisão corporativa."""

    def test_post_modelo_de_api_fora_da_politica_nao_salva(self, admin_client, tenant):
        # api_openai é compatível com a dimensão do índice: só a política
        # pode estar negando (isolamento da variável sob teste).
        PoliticaProcessamentoExterno.objects.create(
            habilitado=True, provedores_autorizados="gemini"
        )

        admin_client.post(_url(), _corpo(modelo_embeddings=MODELO_OPENAI))

        assert not TenantRagConfig.objects.filter(tenant=tenant).exists()

    def test_post_modelo_de_api_autorizado_pela_politica_salva(self, admin_client, tenant):
        PoliticaProcessamentoExterno.objects.create(
            habilitado=True, provedores_autorizados="openai"
        )

        admin_client.post(_url(), _corpo(modelo_embeddings=MODELO_OPENAI))

        config = TenantRagConfig.objects.get(tenant=tenant)
        assert config.modelo_embeddings == MODELO_OPENAI

    def test_post_gemini_sem_politica_nao_salva(self, admin_client, tenant):
        response = admin_client.post(_url(), _corpo())

        assert response.status_code == 302
        assert not TenantRagConfig.objects.filter(tenant=tenant).exists()

    def test_post_gemini_com_politica_negada_nao_libera_modelo(self, admin_client, tenant):
        PoliticaProcessamentoExterno.objects.create(
            habilitado=False, provedores_autorizados="gemini"
        )

        admin_client.post(_url(), _corpo())

        assert not TenantRagConfig.objects.filter(tenant=tenant).exists()

    def test_post_modelo_local_sempre_permite(self, admin_client, tenant):
        admin_client.post(_url(), _corpo(modelo_embeddings=MODELO_LOCAL, embedding_api_key=""))

        assert TenantRagConfig.objects.get(tenant=tenant).modelo_embeddings == MODELO_LOCAL


class TestFlagsDeCamadasDosAgentes:
    """A tela mostra as camadas de RAG por agente; empresa parte desligada."""

    def test_lista_camadas_e_empresa_desabilitada_por_padrao(self, admin_client, tenant):
        from agente_runtime.models import AgentTemplate

        departamento = Department.objects.create(name="Comercial", tenant=tenant)
        sem_flags = AgentTemplate.objects.create(department=departamento, name="Atendente")
        com_empresa = AgentTemplate.objects.create(
            department=departamento, name="Diretor", rag_camadas=["empresa"]
        )

        response = admin_client.get(_url())

        assert response.status_code == 200
        camadas = {item["nome"]: item for item in response.context["camadas_por_agente"]}
        assert camadas[sem_flags.name]["empresa_ativa"] is False
        assert camadas[sem_flags.name]["camadas"] == []
        assert camadas[com_empresa.name]["empresa_ativa"] is True
        html = response.content.decode()
        assert "Camadas de conhecimento" in html
