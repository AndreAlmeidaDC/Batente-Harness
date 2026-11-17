# TRACE: 008-alta-coesao-baixo-acoplamento | Testes para a view de importacao de plugins (plugin:plugin_importar). | sha256:6b94bece
# TRACE: 008-alta-coesao-baixo-acoplamento | Testes de importacao de plugins (zip e arquivos avulsos). | sha256:placeholder
"""Testes para a view de importacao de plugins (plugin:plugin_importar)."""

import io
import json
import zipfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings
from django.urls import reverse
import pytest

from plugin.models import Plugin

from multi_tenant.models import Department, Employee, Tenant


def _criar_superuser():
    return User.objects.create_superuser(
        username="admin", email="admin@exemplo.com", password="admin123"
    )


def _cliente_logado(nome="admin", senha="admin123"):
    cliente = Client()
    assert cliente.login(username=nome, password=senha)
    return cliente


def _zip_plugin(nome="plugin-teste", versao="1.0.0", componentes=None):
    """Constrói um .zip em memória com manifest.json válido."""
    if componentes is None:
        componentes = [{"tipo": "tool", "nome": "ola_mundo", "descricao": "Saudação"}]
    manifest = {
        "name": nome,
        "version": versao,
        "description": "Plugin de teste",
        "components": componentes,
        "permissions": [],
        "python_deps": [],
    }
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest))
    buffer.seek(0)
    return buffer.read()


@pytest.mark.django_db
def test_importar_get_acessivel_ao_supervisor():
    """GET na página de importação é acessível a um super admin."""
    _criar_superuser()
    url = reverse("plugin:plugin_importar")
    resp = _cliente_logado().get(url)
    assert resp.status_code == 200


@pytest.mark.django_db
def test_importar_zip_valido_cria_plugin(settings, tmp_path):
    """Upload de .zip válido cria o Plugin, grava arquivo_zip e redireciona."""
    settings.MEDIA_ROOT = str(tmp_path / "media")
    _criar_superuser()
    url = reverse("plugin:plugin_importar")
    dados = _zip_plugin(nome="minha-importacao", versao="1.0.0")
    resp = _cliente_logado().post(
        url,
        {"arquivo_zip": SimpleUploadedFile("plugin.zip", dados, "application/zip")},
    )
    assert resp.status_code == 302
    plugin = Plugin.objects.get(name="minha-importacao")
    assert plugin.version == "1.0.0"
    assert plugin.status == "INSTALLED"
    assert plugin.checksum_sha256 != ""
    assert plugin.arquivo_zip


@pytest.mark.django_db
def test_importar_zip_valido_usa_usuario_logado(settings, tmp_path, duas_empresas):
    """Supervisor do departamento consegue importar."""
    settings.MEDIA_ROOT = str(tmp_path / "media")
    _criar_superuser()  # middleware precisa de pelo menos um super user
    # Política ativa do tenant A liberando plugins (guardrail fail-closed).
    from interface_no_code.models import PoliticaIA

    PoliticaIA.objects.create(
        tenant=duas_empresas.a.tenant,
        versao=1,
        ativo=True,
        plugin_habilitado=True,
        plugin_classificacao_maxima="critico",
        plugin_permissoes_permitidas="sandbox:execute,network:egress,fs:write",
    )
    url = reverse("plugin:plugin_importar")
    dados = _zip_plugin(nome="plugin-do-supervisor", versao="1.0.0")
    resp = duas_empresas.a.cliente.post(
        url,
        {"arquivo_zip": SimpleUploadedFile("plugin.zip", dados, "application/zip")},
    )
    assert resp.status_code == 302
    assert Plugin.objects.filter(name="plugin-do-supervisor").exists()


@pytest.mark.django_db
def test_importar_zip_corrompido_retorna_erro():
    """Upload de .zip corrompido re-renderiza o form com mensagem de erro."""
    _criar_superuser()
    url = reverse("plugin:plugin_importar")
    resp = _cliente_logado().post(
        url,
        {
            "arquivo_zip": SimpleUploadedFile(
                "plugin.zip", b"nao e um zip valido", "application/zip"
            )
        },
    )
    assert resp.status_code == 200
    assert not Plugin.objects.exists()


@pytest.mark.django_db
def test_importar_arquivos_avulsos_validos(settings, tmp_path):
    """Upload de arquivos avulsos com manifest.json cria o Plugin."""
    settings.MEDIA_ROOT = str(tmp_path / "media")
    _criar_superuser()
    url = reverse("plugin:plugin_importar")
    manifest = json.dumps(
        {
            "name": "plugin-avulso",
            "version": "2.0.0",
            "components": [{"tipo": "skill", "nome": "minha_skill"}],
            "permissions": [],
            "python_deps": [],
        }
    )
    resp = _cliente_logado().post(
        url,
        {
            "arquivos_avulsos": [
                SimpleUploadedFile("manifest.json", manifest.encode(), "application/json"),
            ]
        },
    )
    assert resp.status_code == 302
    plugin = Plugin.objects.get(name="plugin-avulso")
    assert plugin.version == "2.0.0"


@pytest.mark.django_db
def test_importar_avulso_sem_manifest_retorna_erro():
    """Arquivos avulsos sem manifest.json retornam erro e não criam plugin."""
    _criar_superuser()
    url = reverse("plugin:plugin_importar")
    resp = _cliente_logado().post(
        url,
        {"arquivos_avulsos": [SimpleUploadedFile("SKILL.md", b"# skill", "text/markdown")]},
    )
    assert resp.status_code == 200
    assert not Plugin.objects.exists()


@pytest.mark.django_db
def test_importar_sem_arquivos_retorna_erro():
    """POST sem arquivo retorna erro e não cria plugin."""
    _criar_superuser()
    url = reverse("plugin:plugin_importar")
    resp = _cliente_logado().post(url, {})
    assert resp.status_code == 200
    assert not Plugin.objects.exists()


@pytest.mark.django_db
def test_importar_nao_supervisor_retorna_403():
    """Usuário sem papel de supervisor não pode importar (403).
    Um super user existe no banco apenas para o middleware não redirecionar."""
    _criar_superuser()

    tenant = Tenant.objects.create(name="Empresa Comum", active_plan_status="ACTIVE")
    depto = Department.objects.create(tenant=tenant, name="Matriz", kind=Department.KIND_MATRIZ)
    user = User.objects.create_user(username="comum", password="senha-123")
    Employee.objects.create(user=user, department=depto)  # não é admin

    cliente = Client()
    assert cliente.login(username="comum", password="senha-123")

    url = reverse("plugin:plugin_importar")
    resp = cliente.get(url)
    assert resp.status_code == 403
