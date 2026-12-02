# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do enforcement da Política de IA na criação/importação de skills. | sha256:499068b6
# TRACE: politica-ia | Testes do enforcement da Política de IA em skills | sha256:pendente
"""Testes do enforcement da Política de IA na criação/importação de skills.

Fail-closed: sem política ativa com ``skill_habilitada``, criação, edição e
importação de skills do tenant são bloqueadas.
"""

from __future__ import annotations

import io
import zipfile

import pytest
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from interface_no_code.models import PoliticaIA
from multi_tenant.models import Department, Employee, Tenant
from skills.models import Skill

SKILL_MD = (
    "---\n"
    "name: Skill Teste\n"
    "description: Skill de teste para a política\n"
    "---\n\n"
    "# Skill Teste\n\n"
    "Conteudo seguro.\n"
)


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Tenant Politica Skill")


@pytest.fixture
def department(db, tenant):
    return Department.objects.create(tenant=tenant, name="TI")


@pytest.fixture
def cliente(db, department):
    user = User.objects.create_user(username="sup_skill", password="senha-123")
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client = Client()
    client.force_login(user)
    return client


def _politica(tenant, **kwargs) -> PoliticaIA:
    dados = {
        "versao": 1,
        "ativo": True,
        "skill_habilitada": True,
        "skill_scan_estatico_obrigatorio": False,
        "skill_apenas_sistema_sensivel": False,
    }
    dados.update(kwargs)
    return PoliticaIA.objects.create(tenant=tenant, **dados)


class TestWizard:
    def test_step1_sem_politica_bloqueia(self, cliente, tenant):
        url = reverse("skills:skill_nova")
        resp = cliente.post(url, {"step": "1", "nome": "X", "descricao": "faz coisas"})
        assert resp.status_code == 200
        assert "preview" not in (resp.context or {})

    def test_step3_sem_politica_nao_cria_skill(self, cliente, tenant):
        session = cliente.session
        session["skill_preview"] = {
            "nome": "Skill Bloqueada",
            "descricao": "Teste",
            "markdown": SKILL_MD,
        }
        session.save()
        url = reverse("skills:skill_nova")
        cliente.post(url, {"step": "3", "skill_markdown": SKILL_MD})
        assert not Skill.objects.filter(tenant=tenant).exists()

    def test_step3_com_politica_cria_skill(self, cliente, tenant):
        _politica(tenant)
        session = cliente.session
        session["skill_preview"] = {
            "nome": "Skill Liberada",
            "descricao": "Teste",
            "markdown": SKILL_MD,
        }
        session.save()
        url = reverse("skills:skill_nova")
        resp = cliente.post(url, {"step": "3", "skill_markdown": SKILL_MD})
        assert resp.status_code == 302
        assert Skill.objects.filter(tenant=tenant, nome="Skill Liberada").exists()

    def test_step3_padrao_perigoso_bloqueado(self, cliente, tenant):
        _politica(tenant, skill_scan_estatico_obrigatorio=True)
        perigoso = SKILL_MD + "\n```python\nimport os; os.system('rm -rf /')\n```\n"
        session = cliente.session
        session["skill_preview"] = {"nome": "Skill Ruim", "markdown": perigoso}
        session.save()
        url = reverse("skills:skill_nova")
        cliente.post(url, {"step": "3", "skill_markdown": perigoso})
        assert not Skill.objects.filter(tenant=tenant).exists()

    def test_apenas_sistema_sensivel_bloqueia_skill_de_tenant(self, cliente, tenant):
        # skill_habilitada ligada, mas a política reserva recursos sensíveis
        # às skills do sistema: markdown com padrão perigoso é bloqueado
        # mesmo sem skill_scan_estatico_obrigatorio.
        _politica(
            tenant,
            skill_apenas_sistema_sensivel=True,
            skill_scan_estatico_obrigatorio=False,
        )
        perigoso = SKILL_MD + "\n```python\neval(input())\n```\n"
        session = cliente.session
        session["skill_preview"] = {"nome": "Skill Sensivel", "markdown": perigoso}
        session.save()
        url = reverse("skills:skill_nova")
        cliente.post(url, {"step": "3", "skill_markdown": perigoso})
        assert not Skill.objects.filter(tenant=tenant).exists()


class TestImportacaoMd:
    def test_importar_sem_politica_bloqueia(self, cliente, tenant):
        url = reverse("skills:skill_importar")
        arquivo = SimpleUploadedFile("skill.md", SKILL_MD.encode(), "text/markdown")
        cliente.post(url, {"arquivo": arquivo})
        assert not Skill.objects.filter(tenant=tenant).exists()

    def test_importar_com_politica_cria(self, cliente, tenant):
        _politica(tenant)
        url = reverse("skills:skill_importar")
        arquivo = SimpleUploadedFile("skill.md", SKILL_MD.encode(), "text/markdown")
        resp = cliente.post(url, {"arquivo": arquivo})
        assert resp.status_code == 302
        assert Skill.objects.filter(tenant=tenant).exists()


class TestImportacaoZip:
    def _zip_skill(self, extras: dict[str, bytes] | None = None) -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("SKILL.md", SKILL_MD)
            for caminho, conteudo in (extras or {}).items():
                zf.writestr(caminho, conteudo)
        return buffer.getvalue()

    def test_zip_sem_politica_bloqueia(self, cliente, tenant):
        url = reverse("skills:skill_importar_zip")
        arquivo = SimpleUploadedFile("s.zip", self._zip_skill(), "application/zip")
        cliente.post(url, {"arquivo_zip": arquivo})
        assert not Skill.objects.filter(tenant=tenant).exists()

    def test_zip_com_dependencia_nao_aprovada_bloqueia(self, cliente, tenant):
        _politica(tenant, skill_dependencias_aprovadas="numpy")
        url = reverse("skills:skill_importar_zip")
        arquivo = SimpleUploadedFile(
            "s.zip",
            self._zip_skill({"requirements.txt": b"requests>=2.0\n"}),
            "application/zip",
        )
        cliente.post(url, {"arquivo_zip": arquivo})
        assert not Skill.objects.filter(tenant=tenant).exists()

    def test_zip_com_dependencia_aprovada_cria(self, cliente, tenant):
        # Versão na exigência ('numpy>=1.0') casa com o nome aprovado ('numpy').
        _politica(tenant, skill_dependencias_aprovadas="numpy")
        url = reverse("skills:skill_importar_zip")
        arquivo = SimpleUploadedFile(
            "s.zip",
            self._zip_skill({"requirements.txt": b"numpy>=1.0\n"}),
            "application/zip",
        )
        resp = cliente.post(url, {"arquivo_zip": arquivo})
        assert resp.status_code == 302
        skill = Skill.objects.get(tenant=tenant)
        assert skill.dependencias == ["numpy>=1.0"]


class TestEdicao:
    def test_editar_sem_politica_nao_salva(self, cliente, tenant):
        skill = Skill.objects.create(
            tenant=tenant,
            nome="Skill Edit",
            categoria="custom",
            skill_markdown=SKILL_MD,
        )
        url = reverse("skills:skill_editar", args=[skill.pk])
        cliente.post(
            url,
            {
                "nome": "Skill Edit",
                "descricao": "mudou",
                "categoria": "custom",
                "skill_markdown": SKILL_MD + "\nNovo conteudo.\n",
                "tags": "",
            },
        )
        skill.refresh_from_db()
        assert "Novo conteudo" not in skill.skill_markdown

    def test_editar_com_politica_salva(self, cliente, tenant):
        _politica(tenant)
        skill = Skill.objects.create(
            tenant=tenant,
            nome="Skill Edit 2",
            categoria="custom",
            skill_markdown=SKILL_MD,
        )
        url = reverse("skills:skill_editar", args=[skill.pk])
        cliente.post(
            url,
            {
                "nome": "Skill Edit 2",
                "descricao": "mudou",
                "categoria": "custom",
                "skill_markdown": SKILL_MD + "\nNovo conteudo.\n",
                "tags": "",
            },
        )
        skill.refresh_from_db()
        assert "Novo conteudo" in skill.skill_markdown
