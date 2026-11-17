# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do enforcement da Política de IA nas views de plugins. | sha256:c5c067b1
# TRACE: politica-ia | Testes do enforcement da Política de IA em plugins | sha256:pendente
"""Testes do enforcement da Política de IA nas views de plugins.

Fail-closed: sem política ativa com ``plugin_habilitado``, ativação,
reativação e importação de plugins são bloqueadas.
"""

from __future__ import annotations

import pytest
from django.contrib.auth.models import User
from django.test import Client
from django.urls import reverse

from interface_no_code.models import PoliticaIA
from multi_tenant.models import Department, Employee, Tenant
from plugin.models import Plugin, PluginActivation, PluginPreset


@pytest.fixture
def tenant(db):
    return Tenant.objects.create(name="Tenant Politica Plugin")


@pytest.fixture
def department(db, tenant):
    return Department.objects.create(tenant=tenant, name="TI")


@pytest.fixture
def cliente(db, department):
    user = User.objects.create_user(username="sup_plugin", password="senha-123")
    Employee.objects.create(user=user, department=department, is_tenant_admin=True)
    client = Client()
    client.force_login(user)
    return client


@pytest.fixture
def preset(db):
    return PluginPreset.objects.create(
        nome="Plugin Demo",
        slug="plugin-demo",
        categoria="dados",
    )


def _politica(tenant, **kwargs) -> PoliticaIA:
    dados = {
        "versao": 1,
        "ativo": True,
        "plugin_habilitado": True,
        "plugin_classificacao_maxima": "critico",
        "plugin_checksum_obrigatorio": False,
    }
    dados.update(kwargs)
    return PoliticaIA.objects.create(tenant=tenant, **dados)


class TestAtivacaoDePreset:
    def test_sem_politica_bloqueia_ativacao(self, cliente, tenant, preset):
        url = reverse("plugin:plugin_ativar", args=[preset.pk])
        cliente.get(url)
        assert not PluginActivation.objects.filter(tenant=tenant).exists()

    def test_politica_com_plugins_desabilitados_bloqueia(self, cliente, tenant, preset):
        _politica(tenant, plugin_habilitado=False)
        url = reverse("plugin:plugin_ativar", args=[preset.pk])
        cliente.get(url)
        assert not PluginActivation.objects.filter(tenant=tenant).exists()

    def test_politica_liberada_ativa(self, cliente, tenant, preset):
        _politica(tenant)
        url = reverse("plugin:plugin_ativar", args=[preset.pk])
        resp = cliente.get(url)
        assert resp.status_code == 302
        assert PluginActivation.objects.filter(tenant=tenant, is_active=True).exists()

    def test_classificacao_acima_do_maximo_bloqueia(self, cliente, tenant, preset):
        # Preset não-base é classificado como "medio" pela política.
        _politica(tenant, plugin_classificacao_maxima="baixo")
        url = reverse("plugin:plugin_ativar", args=[preset.pk])
        cliente.get(url)
        assert not PluginActivation.objects.filter(tenant=tenant).exists()

    def test_submit_sem_politica_bloqueia(self, cliente, tenant, preset):
        _politica(tenant, plugin_habilitado=False)
        url = reverse("plugin:plugin_ativar_submit", args=[preset.pk])
        cliente.post(url, {})
        assert not PluginActivation.objects.filter(tenant=tenant).exists()


class TestReativacao:
    def _ativacao(self, tenant, department, preset, **kwargs):
        dados = {
            "tenant": tenant,
            "department": department,
            "name": preset.nome,
            "preset_origin": preset,
            "is_active": False,
            "status": "inactive",
        }
        dados.update(kwargs)
        return PluginActivation.objects.create(**dados)

    def test_reativacao_bloqueada_sem_politica(self, cliente, tenant, department, preset):
        ativacao = self._ativacao(tenant, department, preset)
        url = reverse("plugin:plugin_toggle", args=[ativacao.pk])
        cliente.post(url)
        ativacao.refresh_from_db()
        assert ativacao.is_active is False

    def test_reativacao_liberada(self, cliente, tenant, department, preset):
        _politica(tenant)
        ativacao = self._ativacao(tenant, department, preset)
        url = reverse("plugin:plugin_toggle", args=[ativacao.pk])
        cliente.post(url)
        ativacao.refresh_from_db()
        assert ativacao.is_active is True

    def test_reativacao_com_plugin_acima_do_maximo_bloqueada(
        self, cliente, tenant, department, preset
    ):
        plugin = Plugin.objects.create(
            name="plugin-critico",
            version="1.0.0",
            classificacao_seguranca="critico",
            checksum_sha256="abc123",
        )
        ativacao = self._ativacao(tenant, department, preset, plugin=plugin)
        _politica(tenant, plugin_classificacao_maxima="medio")
        url = reverse("plugin:plugin_toggle", args=[ativacao.pk])
        cliente.post(url)
        ativacao.refresh_from_db()
        assert ativacao.is_active is False

    def test_desativacao_sempre_permitida(self, cliente, tenant, department, preset):
        # Sem política: desativar é sempre seguro (não passa pelo gate).
        ativacao = self._ativacao(tenant, department, preset, is_active=True, status="active")
        url = reverse("plugin:plugin_toggle", args=[ativacao.pk])
        cliente.post(url)
        ativacao.refresh_from_db()
        assert ativacao.is_active is False


class TestImportacao:
    def test_importacao_bloqueada_sem_politica(self, cliente, tenant, settings, tmp_path):
        import io
        import json
        import zipfile

        from django.core.files.uploadedfile import SimpleUploadedFile

        settings.MEDIA_ROOT = str(tmp_path / "media")
        manifest = {
            "name": "plugin-bloqueado",
            "version": "1.0.0",
            "components": [],
            "permissions": [],
            "python_deps": [],
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", json.dumps(manifest))
        buffer.seek(0)

        url = reverse("plugin:plugin_importar")
        cliente.post(
            url,
            {"arquivo_zip": SimpleUploadedFile("p.zip", buffer.read(), "application/zip")},
        )
        assert not Plugin.objects.filter(name="plugin-bloqueado").exists()

    def test_importacao_liberada_cria_plugin_ativo(self, cliente, tenant, settings, tmp_path):
        import io
        import json
        import zipfile

        from django.core.files.uploadedfile import SimpleUploadedFile

        settings.MEDIA_ROOT = str(tmp_path / "media")
        _politica(tenant)
        manifest = {
            "name": "plugin-liberado",
            "version": "1.0.0",
            "components": [],
            "permissions": [],
            "python_deps": [],
        }
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("manifest.json", json.dumps(manifest))
        buffer.seek(0)

        url = reverse("plugin:plugin_importar")
        resp = cliente.post(
            url,
            {"arquivo_zip": SimpleUploadedFile("p.zip", buffer.read(), "application/zip")},
        )
        assert resp.status_code == 302
        plugin = Plugin.objects.get(name="plugin-liberado")
        assert plugin.is_enabled is True
