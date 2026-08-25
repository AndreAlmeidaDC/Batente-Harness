"""Testes do app de auditoria."""

import pytest
from django.test import Client
from django.urls import reverse


@pytest.mark.django_db
def test_dashboard_auditoria_renders():
    """Dashboard de auditoria renderiza para supervisor."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:dashboard"))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Auditoria" in html


@pytest.mark.django_db
def test_dashboard_auditoria_negado_sem_papel():
    """Funcionario sem permissao nao ve o dashboard."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("funcionario", dept, username="cli")

    client = Client()
    assert client.login(username="cli", password="admin123")
    resp = client.get(reverse("auditoria:dashboard"))
    assert resp.status_code == 403


@pytest.mark.django_db
def test_exportar_csv_renders():
    """Exportacao CSV funciona para supervisor."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:exportar_csv"))
    assert resp.status_code == 200
    assert resp["Content-Type"] == "text/csv"


@pytest.mark.django_db
def test_exportar_json_renders():
    """Exportacao JSON funciona para supervisor."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:exportar_json"))
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/json"


@pytest.mark.django_db
def test_sessao_timeline_renders():
    """Timeline de sessao renderiza para supervisor."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario
    from agente_runtime.models import AgentTemplate, AgentSession

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    template = AgentTemplate.objects.create(
        name="Agente Teste",
        department=dept,
    )
    sessao = AgentSession.objects.create(
        agent_template=template,
        employee=dept.employees.first(),
        status="COMPLETED",
    )

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:sessao_timeline", args=[sessao.id]))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Timeline" in html


@pytest.mark.django_db
def test_sessao_grafo_renders():
    """Grafo de sessao renderiza para supervisor."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario
    from agente_runtime.models import AgentTemplate, AgentSession

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    template = AgentTemplate.objects.create(
        name="Agente Teste",
        department=dept,
    )
    sessao = AgentSession.objects.create(
        agent_template=template,
        employee=dept.employees.first(),
        status="COMPLETED",
    )

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:sessao_grafo", args=[sessao.id]))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Grafo" in html
    assert "vis-network" in html


@pytest.mark.django_db
def test_dashboard_conformidade_score():
    """Dashboard exibe score de conformidade."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:dashboard"))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Score de Conformidade" in html
    assert "LGPD" in html


@pytest.mark.django_db
def test_dashboard_filtros():
    """Dashboard aceita filtros por agente, departamento e status."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:dashboard"), {
        "agente": "",
        "departamento": "",
        "status": "COMPLETED",
        "dias": 7,
    })
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Dashboard de Auditoria" in html
