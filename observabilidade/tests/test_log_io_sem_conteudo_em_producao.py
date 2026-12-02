# TRACE: 008-alta-coesao-baixo-acoplamento | Item 32: log de INPUT/OUTPUT não expõe o texto da conversa (LGPD). | sha256:cf280f98
"""Item 32: log de INPUT/OUTPUT não expõe o texto da conversa (LGPD).

Em produção `LOG_CONTEUDO_CONVERSA=False` (default do `base.py`) e o log
registra só metadados (`chars=N`). O texto aparece apenas quando a flag
está ligada (`dev.py`). A conversa integral continua em
`auditoria.SessionIO`, que passou a ter retenção própria (tabela
`session_io` — prazo operacional).
"""

import logging
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import User
from django.test import override_settings

from agente_runtime.grafo.react_loop_helpers import _registrar_io, logar_io

CONTEUDO = "CPF 123.456.789-00, senha42 e mensagem secreta"


def _sessao_fake():
    return SimpleNamespace(id="12345678-abcd-ef00-face-000000000001")


def test_log_io_sem_conteudo_em_producao(caplog):
    """Sem a flag, o log carrega só metadados — nunca o texto da conversa."""
    with override_settings(LOG_CONTEUDO_CONVERSA=False):
        with caplog.at_level(logging.INFO):
            logar_io(logging.getLogger("teste.item32"), _sessao_fake(), "input", CONTEUDO)
            logar_io(logging.getLogger("teste.item32"), _sessao_fake(), "output", CONTEUDO)

    texto = caplog.text
    assert "123.456.789-00" not in texto
    assert "senha42" not in texto
    assert "mensagem secreta" not in texto
    assert "INPUT | chars=" in texto
    assert "OUTPUT | chars=" in texto
    assert f"chars={len(CONTEUDO)}" in texto


def test_log_io_com_conteudo_somente_com_flag_ligada(caplog):
    """Com a flag (dev), o trecho de 200 chars aparece para diagnóstico."""
    with override_settings(LOG_CONTEUDO_CONVERSA=True):
        with caplog.at_level(logging.INFO):
            logar_io(logging.getLogger("teste.item32"), _sessao_fake(), "input", CONTEUDO)

    assert "mensagem secreta" in caplog.text
    assert "INPUT |" in caplog.text


def test_log_io_respeita_flag_ausente_como_false(caplog):
    """Helper sem a flag definida assume False (metadados) — seguro por padrão."""
    from django.conf import settings

    original = settings.LOG_CONTEUDO_CONVERSA
    try:
        del settings.LOG_CONTEUDO_CONVERSA
        with caplog.at_level(logging.INFO):
            logar_io(logging.getLogger("teste.item32"), _sessao_fake(), "input", CONTEUDO)
    finally:
        settings.LOG_CONTEUDO_CONVERSA = original

    assert "senha42" not in caplog.text
    assert "chars=" in caplog.text


@pytest.mark.django_db
def test_sessao_io_continua_com_conteudo_para_auditoria():
    """A conversa integral sai do LOG e permanece em SessionIO (audit trail)."""
    from agente_runtime.models import AgentSession, AgentTemplate
    from auditoria.models import SessionIO
    from multi_tenant.models import Department, Employee, Tenant

    tenant = Tenant.objects.create(name="Empresa Log LGPD")
    dep = Department.objects.create(tenant=tenant, name="Ops")
    user = User.objects.create_user(username="func_log_lgpd", password="senha-forte-123")
    emp = Employee.objects.create(user=user, department=dep)
    template = AgentTemplate.objects.create(department=dep, name="Agente")
    sessao = AgentSession.objects.create(agent_template=template, employee=emp, status="COMPLETED")

    with override_settings(LOG_CONTEUDO_CONVERSA=False):
        logar_io(logging.getLogger("teste.item32"), sessao, "input", CONTEUDO)
        _registrar_io(sessao, 0, "input", CONTEUDO)

    registro = SessionIO.objects.get(session=sessao, papel="input")
    assert registro.conteudo == CONTEUDO
