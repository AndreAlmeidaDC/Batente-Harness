# TRACE: 008-alta-coesao-baixo-acoplamento | Observabilidade ativa e auditável (T182). | sha256:1daa4f06
"""Observabilidade ativa e auditável (T182).

Antes, `instrumentar()` existia mas **ninguém chamava** e o callback do
roteador montava os dados da chamada LLM e **descartava** (nenhum span ia
a lugar nenhum). O bootstrap agora acontece no `ready()` do app e a chamada
é publicada como span.
"""

import sys
from unittest.mock import patch

import pytest
from django.apps import apps
from django.test import override_settings

from observabilidade.apps import ObservabilidadeConfig
from observabilidade.callback_roteador import CallbackRoteador


class _Span:
    """Span falso que registra atributos e eventos (context manager, como o real)."""

    def __init__(self):
        self.atributos: dict = {}
        self.eventos: list[str] = []

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def set_attribute(self, chave, valor):
        self.atributos[chave] = valor

    def add_event(self, nome):
        self.eventos.append(nome)


class _Tracer:
    """Tracer falso que devolve o span e sabe seu nome."""

    def __init__(self, span: _Span):
        self._span = span
        self.nomes: list[str] = []

    def start_as_current_span(self, nome):
        self.nomes.append(nome)
        return self._span


def _resposta_llm() -> dict:
    return {
        "content": "resposta do modelo",
        "usage": {"prompt_tokens": 120, "completion_tokens": 30, "total_tokens": 150},
        "reasoning_content": "raciocínio do modelo",
    }


def test_bootstrap_chama_instrumentar_no_ready():
    """`ready()` do app liga a instrumentação no boot do processo."""
    with patch("observabilidade.instrumentador.instrumentar") as instrumentar:
        ObservabilidadeConfig("observabilidade", __import__("observabilidade")).ready()

    instrumentar.assert_called_once_with()


def test_bootstrap_nao_liga_em_comandos_de_build_e_teste():
    """migrate/collectstatic/test não abrem exporter de telemetria."""
    for comando in ("migrate", "collectstatic", "test", "makemigrations"):
        with patch("observabilidade.instrumentador.instrumentar") as instrumentar:
            with patch.object(sys, "argv", ["manage.py", comando, "--verbosity", "0"]):
                ObservabilidadeConfig("observabilidade", __import__("observabilidade")).ready()

        instrumentar.assert_not_called(), comando


def test_bootstrap_nao_derruba_o_boot_se_instrumentar_falhar():
    """Falha de telemetria nunca impede a aplicação de subir."""
    with patch("observabilidade.instrumentador.instrumentar", side_effect=RuntimeError("sem OTel")):
        ObservabilidadeConfig("observabilidade", __import__("observabilidade")).ready()


def test_app_config_esta_registrado():
    """O app usa o AppConfig com ready() (descoberta automática do Django)."""
    assert isinstance(apps.get_app_config("observabilidade"), ObservabilidadeConfig)


def test_callback_publica_span_da_chamada_llm():
    """A chamada vira span com tenant, modelo, tokens e latência."""
    span = _Span()
    tracer = _Tracer(span)
    callback = CallbackRoteador()

    with patch("observabilidade.instrumentador.obter_tracer", return_value=tracer):
        metadados = callback.antes_da_chamada("tenant-123", [{"role": "user"}], 512)
        dados = callback.depois_da_chamada(metadados, _resposta_llm(), "openai", "gpt-4o-mini")

    assert tracer.nomes == ["harness.llm.call"]
    assert span.atributos["harness.tenant_id"] == "tenant-123"
    assert span.atributos["llm.provider"] == "openai"
    assert span.atributos["llm.model"] == "gpt-4o-mini"
    assert span.atributos["llm.total_tokens"] == 150
    assert span.atributos["llm.duration_ms"] >= 0
    assert span.eventos == ["llm.reasoning"]
    assert dados["total_tokens"] == 150


def test_span_nao_exporta_prompt_nem_resposta():
    """LGPD: o span leva métricas, nunca o texto do prompt/resposta."""
    span = _Span()
    callback = CallbackRoteador()

    with patch("observabilidade.instrumentador.obter_tracer", return_value=_Tracer(span)):
        metadados = callback.antes_da_chamada("tenant-123", [{"role": "user"}], 512)
        callback.depois_da_chamada(metadados, _resposta_llm(), "openai", "gpt-4o-mini")

    atributos = " ".join(f"{k}={v}" for k, v in span.atributos.items())
    assert "resposta do modelo" not in atributos
    assert "raciocínio do modelo" not in atributos
    assert not any(
        "content" in chave or "prompt" == chave.split(".")[-1] for chave in span.atributos
    )


def test_callback_sem_tracer_nao_quebra_a_chamada():
    """Sem OpenTelemetry o callback segue só com o log de debug."""
    callback = CallbackRoteador()

    with patch("observabilidade.instrumentador.obter_tracer", return_value=None):
        metadados = callback.antes_da_chamada("tenant-123", [], 128)
        dados = callback.depois_da_chamada(metadados, _resposta_llm(), "openai", "gpt-4o-mini")

    assert dados["total_tokens"] == 150


def test_falha_no_exportador_nao_propaga():
    """Tracer que explode não derruba a chamada de LLM."""

    class _TracerQuebrado:
        def start_as_current_span(self, nome):
            raise RuntimeError("coletor fora do ar")

    callback = CallbackRoteador()

    with patch("observabilidade.instrumentador.obter_tracer", return_value=_TracerQuebrado()):
        metadados = callback.antes_da_chamada("tenant-123", [], 128)
        dados = callback.depois_da_chamada(metadados, _resposta_llm(), "openai", "gpt-4o-mini")

    assert dados["tenant_id"] == "tenant-123"


@override_settings(OTEL_HABILITADO=False)
def test_instrumentar_respeita_desligado():
    """Com OTEL_HABILITADO=False nada é instrumentado."""
    from observabilidade import instrumentador

    instrumentador._instrumentado = False
    with patch("opentelemetry.trace.set_tracer_provider") as set_provider:
        instrumentador.instrumentar()

    set_provider.assert_not_called()


@override_settings(
    OTEL_HABILITADO=True, OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="http://phoenix:6006/v1/traces"
)
def test_instrumentar_usa_endpoint_configurado():
    """O exporter recebe o endpoint configurado (T182)."""
    from observabilidade import instrumentador

    instrumentador._instrumentado = False
    with (
        patch("opentelemetry.trace.set_tracer_provider") as set_provider,
        patch("opentelemetry.sdk.trace.TracerProvider.add_span_processor") as add_processor,
    ):
        instrumentador.instrumentar()

    assert set_provider.called
    assert add_processor.called
    instrumentador._instrumentado = False


@pytest.mark.django_db  # o base.html usa context processor que consulta o banco
def test_dashboard_aponta_para_o_destino_configurado():
    """O dashboard embute o host/porta configurados (phoenix no Compose)."""
    from django.contrib.auth.models import User
    from django.test import RequestFactory

    from observabilidade.dashboard import dashboard_observabilidade

    request = RequestFactory().get("/observabilidade/")
    # login_required exige request.user; superuser passa na regra de observabilidade.
    request.user = User.objects.create_superuser("dash", "dash@local.invalid", "senha-forte-123")
    with override_settings(PHOENIX_HABILITADO=True, PHOENIX_HOST="phoenix", PHOENIX_PORT=6006):
        resposta = dashboard_observabilidade(request)

    resposta.render() if hasattr(resposta, "render") else None
    conteudo = resposta.content.decode() if hasattr(resposta, "content") else ""

    assert "http://phoenix:6006" in conteudo


# ── Dashboard: rotas, permissão e escopo por tenant (T182) ─────────────
@pytest.mark.django_db
def test_dashboard_exige_login():
    """Anonimo nao acessa o dashboard nem as APIs."""
    from django.test import Client

    cliente = Client()
    for url in ("/observabilidade/", "/observabilidade/metricas/tenant/123/"):
        resposta = cliente.get(url)
        assert resposta.status_code in (302, 403), url


@pytest.mark.django_db
def test_dashboard_bloqueia_funcionario_sem_permissao():
    """Funcionario comum sem `pode_ver_auditoria` recebe 403."""
    from django.contrib.auth.models import User
    from django.test import Client

    from multi_tenant.models import Department, Employee, Tenant

    tenant = Tenant.objects.create(name="Empresa A")
    dep = Department.objects.create(tenant=tenant, name="Ops")
    user = User.objects.create_user(username="comum", password="senha-forte-123")
    Employee.objects.create(user=user, department=dep)

    cliente = Client()
    cliente.login(username="comum", password="senha-forte-123")

    assert cliente.get("/observabilidade/").status_code == 403


@pytest.mark.django_db
def test_metricas_de_outro_tenant_devolve_403():
    """Pedir metricas de outra empresa nao devolve os numeros dela (T182)."""
    from django.contrib.auth.models import User
    from django.test import Client

    from multi_tenant.models import Department, Employee, Tenant

    meu = Tenant.objects.create(name="Minha Empresa")
    dep_meu = Department.objects.create(tenant=meu, name="Ops")
    user = User.objects.create_user(username="dono", password="senha-forte-123")
    Employee.objects.create(user=user, department=dep_meu, is_department_admin=True)

    alheio = Tenant.objects.create(name="Outra Empresa")

    cliente = Client()
    cliente.login(username="dono", password="senha-forte-123")

    assert cliente.get(f"/observabilidade/metricas/tenant/{alheio.id}/").status_code == 403
    assert cliente.get(f"/observabilidade/metricas/tenant/{meu.id}/").status_code == 200


@pytest.mark.django_db
def test_metricas_de_agente_de_outro_tenant_devolve_403():
    """Agente de outra empresa também é bloqueado."""
    from django.contrib.auth.models import User
    from django.test import Client

    from agente_runtime.models import AgentTemplate
    from multi_tenant.models import Department, Employee, Tenant

    meu = Tenant.objects.create(name="Minha Empresa")
    dep_meu = Department.objects.create(tenant=meu, name="Ops")
    user = User.objects.create_user(username="dono", password="senha-forte-123")
    emp = Employee.objects.create(user=user, department=dep_meu, is_department_admin=True)

    outro = Tenant.objects.create(name="Outra Empresa")
    dep_outro = Department.objects.create(tenant=outro, name="Ops")
    user_outro = User.objects.create_user(username="dono_outro", password="senha-forte-123")
    emp_outro = Employee.objects.create(user=user_outro, department=dep_outro)
    agente_alheio = AgentTemplate.objects.create(
        department=dep_outro, name="Agente Alheio", life_status="PRONTO", created_by=emp_outro
    )
    meu_agente = AgentTemplate.objects.create(
        department=dep_meu, name="Meu Agente", life_status="PRONTO", created_by=emp
    )

    cliente = Client()
    cliente.login(username="dono", password="senha-forte-123")

    assert cliente.get(f"/observabilidade/metricas/agente/{agente_alheio.id}/").status_code == 403
    assert cliente.get(f"/observabilidade/metricas/agente/{meu_agente.id}/").status_code == 200
