# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do upload de conhecimento — contrato terminal INDEXED/FAILED (T144). | sha256:5984af20
"""Testes do upload de conhecimento — contrato terminal INDEXED/FAILED (T144).

Cobre a API JSON do wizard (upload_conhecimento), a listagem com filtros
alinhados ao padrão do pipeline (departamento/agente com tenant=NULL) e a
task que converte PENDING órfão em FAILED. Rodar junto na validação
conjunta (nenhum teste é executado nesta etapa).
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from multi_tenant.models import Department, Employee, Tenant
from rag.models import RagDocumento


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Empresa Upload T144")


@pytest.fixture
def department(tenant):
    return Department.objects.create(tenant=tenant, name="TI")


@pytest.fixture
def admin_client(department):
    """Client autenticado cujo gatekeeper resolve request.tenant."""
    client = Client()
    user = User.objects.create_user(username="upload_admin", password="admin123")
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client.force_login(user)
    return client


def _arquivo() -> SimpleUploadedFile:
    return SimpleUploadedFile(
        "politica.txt", b"conteudo da politica interna", content_type="text/plain"
    )


def _falso_indexar(departamento, caminho, **kwargs):
    """Dublê do pipeline: cria o documento em estado terminal."""
    escopo = kwargs.get("escopo", "departamento")
    metadados = kwargs.get("metadados_doc") or {}
    return RagDocumento.objects.create(
        escopo=escopo,
        tenant=departamento.tenant if escopo == "empresa" else None,
        department=departamento,
        agent_template=kwargs.get("agent_template"),
        document_name=metadados.get("document_name", "doc.txt"),
        mime_type=metadados.get("mime_type", ""),
        status="INDEXED",
        chunk_total=3,
    )


class TestUploadProcessa:
    """T144: upload processa até INDEXED e informa chunk_total."""

    def test_indexed_retorna_chunk_total(self, admin_client, department, monkeypatch):
        import rag.pipeline as mod_pipeline

        monkeypatch.setattr(mod_pipeline, "indexar_documento", _falso_indexar)

        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "empresa"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "INDEXED"
        assert data["chunk_total"] == 3
        doc = RagDocumento.objects.get(pk=data["id"])
        assert doc.tenant_id == department.tenant_id
        assert doc.status == "INDEXED"

    def test_failed_retorna_erro_e_continua_terminal(self, admin_client, monkeypatch):
        """Falha do pipeline vira resposta FAILED (nao excecao/500)."""
        import rag.pipeline as mod_pipeline

        def _falha(departamento, caminho, **kwargs):
            doc = _falso_indexar(departamento, caminho, **kwargs)
            doc.status = "FAILED"
            doc.erro = "Arquivo corrompido"
            doc.save(update_fields=["status", "erro"])
            return doc

        monkeypatch.setattr(mod_pipeline, "indexar_documento", _falha)

        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "empresa"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "FAILED"
        assert "corrompido" in data["error"]
        doc = RagDocumento.objects.get(pk=data["id"])
        assert doc.erro == "Arquivo corrompido"

    def test_erro_antes_do_create_retorna_400_sem_registro(self, admin_client, monkeypatch):
        import rag.pipeline as mod_pipeline

        def _explode(departamento, caminho, **kwargs):
            raise ValueError("Escopo invalido")

        monkeypatch.setattr(mod_pipeline, "indexar_documento", _explode)

        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "empresa"},
        )

        assert response.status_code == 400
        assert "error" in response.json()
        assert not RagDocumento.objects.exists()

    def test_arquivo_temporario_e_removido(self, admin_client, monkeypatch):
        """O temp file do upload nao pode sobrar no disco (finally unlink)."""
        import rag.pipeline as mod_pipeline

        caminho_visto: list[str] = []

        def _captura(departamento, caminho, **kwargs):
            caminho_visto.append(caminho)
            return _falso_indexar(departamento, caminho, **kwargs)

        monkeypatch.setattr(mod_pipeline, "indexar_documento", _captura)

        admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "empresa"},
        )

        assert caminho_visto, "pipeline nao foi chamado"
        assert not Path(caminho_visto[0]).exists()


class TestUploadValidacao:
    """T144: entradas invalidas respondem 400 e nao criam registro."""

    def test_sem_arquivo_retorna_400(self, admin_client):
        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"), {"escopo": "empresa"}
        )
        assert response.status_code == 400
        assert not RagDocumento.objects.exists()

    def test_departamento_sem_id_retorna_400(self, admin_client):
        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "departamento"},
        )
        assert response.status_code == 400
        assert not RagDocumento.objects.exists()

    def test_departamento_de_outro_tenant_retorna_400(self, admin_client, db):
        outro_tenant = Tenant.objects.create(name="Outra Empresa")
        depto_alheio = Department.objects.create(tenant=outro_tenant, name="RH")

        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {
                "arquivo": _arquivo(),
                "escopo": "departamento",
                "department_id": str(depto_alheio.id),
            },
        )
        assert response.status_code == 400
        assert not RagDocumento.objects.exists()

    def test_escopo_invalido_retorna_400(self, admin_client):
        response = admin_client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "planeta"},
        )
        assert response.status_code == 400
        assert not RagDocumento.objects.exists()

    def test_sem_tenant_retorna_403(self, department):
        """Usuario sem employee nao tem tenant no gatekeeper."""
        client = Client()
        user = User.objects.create_user(username="sem_employee", password="x")
        client.force_login(user)

        response = client.post(
            reverse("interface_no_code:upload_conhecimento"),
            {"arquivo": _arquivo(), "escopo": "empresa"},
        )
        assert response.status_code == 403
        assert not RagDocumento.objects.exists()


class TestListarConhecimento:
    """T144: listagem encontra docs do pipeline (tenant=NULL em depto/agente)."""

    def test_doc_departamento_tenant_nulo_aparece(self, admin_client, department):
        doc = RagDocumento.objects.create(
            escopo="departamento",
            tenant=None,
            department=department,
            document_name="politica.docx",
            status="INDEXED",
            chunk_total=5,
        )

        response = admin_client.get(
            reverse("interface_no_code:listar_conhecimento"),
            {"escopo": "departamento", "department_id": str(department.id)},
        )

        assert response.status_code == 200
        ids = [item["id"] for item in response.json()["documentos"]]
        assert str(doc.id) in ids

    def test_doc_de_outro_tenant_nao_aparece(self, admin_client, department, db):
        outro_tenant = Tenant.objects.create(name="Empresa Alheia")
        depto_alheio = Department.objects.create(tenant=outro_tenant, name="Financeiro")
        RagDocumento.objects.create(
            escopo="departamento",
            tenant=None,
            department=depto_alheio,
            document_name="segredo.docx",
            status="INDEXED",
        )

        response = admin_client.get(
            reverse("interface_no_code:listar_conhecimento"),
            {"escopo": "departamento", "department_id": str(department.id)},
        )

        assert response.status_code == 200
        assert response.json()["documentos"] == []


class TestSweeperPendentes:
    """T144: task marcar_pendentes_obsoletos converte PENDING antigo em FAILED."""

    def test_pending_antigo_vira_failed(self, tenant, department):
        from rag.tasks import marcar_pendentes_obsoletos

        doc = RagDocumento.objects.create(
            escopo="departamento",
            tenant=None,
            department=department,
            document_name="travado.docx",
            status="PENDING",
        )
        RagDocumento.objects.filter(pk=doc.pk).update(
            created_at=timezone.now() - timedelta(hours=2)
        )

        marcados = marcar_pendentes_obsoletos()

        assert marcados == 1
        doc.refresh_from_db()
        assert doc.status == "FAILED"
        assert "interrompido" in doc.erro

    def test_pending_recente_e_indexado_nao_mudam(self, tenant, department):
        from rag.tasks import marcar_pendentes_obsoletos

        recente = RagDocumento.objects.create(
            escopo="departamento",
            tenant=None,
            department=department,
            document_name="rodando.docx",
            status="PENDING",
        )
        indexado = RagDocumento.objects.create(
            escopo="empresa",
            tenant=tenant,
            document_name="ok.docx",
            status="INDEXED",
        )

        marcados = marcar_pendentes_obsoletos()

        assert marcados == 0
        recente.refresh_from_db()
        indexado.refresh_from_db()
        assert recente.status == "PENDING"
        assert indexado.status == "INDEXED"
