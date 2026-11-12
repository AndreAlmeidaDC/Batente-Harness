# TRACE: 008-alta-coesao-baixo-acoplamento | Testes do app de auditoria. | sha256:461eed56
"""Testes do app de auditoria."""

import pytest
from django.test import Client
from django.urls import reverse

from multi_tenant.models import Department, MachineInstance, PolicyRule, ResourceScope, Tenant
from multi_tenant.services import ExecutionBroker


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
def test_superuser_plataforma_sem_tenant_vai_ao_portal():
    """Super admin sem tenant não fica preso no 403 do painel por empresa.

    O painel é escopado a uma empresa; super admin de plataforma é
    intra-tenant por definição, então é encaminhado ao `super_admin`.
    """
    from django.contrib.auth.models import User

    User.objects.create_superuser("root", "root@exemplo.com", "senha-forte-123")

    client = Client()
    assert client.login(username="root", password="senha-forte-123")
    resp = client.get(reverse("auditoria:dashboard"))

    assert resp.status_code == 302
    assert resp.url == reverse("super_admin:portal")


@pytest.mark.django_db
def test_superuser_com_tenant_acessa_ao_dashboard():
    """Super admin COM vínculo de employee vê o painel da empresa."""
    from django.contrib.auth.models import User

    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    user = User.objects.create_superuser("root2", "root2@exemplo.com", "senha-forte-123")
    from multi_tenant.models import Employee

    Employee.objects.create(user=user, department=dept, is_tenant_admin=True)

    client = Client()
    assert client.login(username="root2", password="senha-forte-123")
    resp = client.get(reverse("auditoria:dashboard"))

    assert resp.status_code == 200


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
def test_exportar_csv_negado_sem_permissao():
    """Funcionario sem permissao de auditoria nao exporta CSV."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("funcionario", dept, username="cli_export")

    client = Client()
    assert client.login(username="cli_export", password="admin123")
    resp = client.get(reverse("auditoria:exportar_csv"))
    assert resp.status_code == 403


@pytest.mark.django_db
def test_exportar_json_negado_sem_permissao():
    """Funcionario sem permissao de auditoria nao exporta JSON."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("funcionario", dept, username="cli_export_json")

    client = Client()
    assert client.login(username="cli_export_json", password="admin123")
    resp = client.get(reverse("auditoria:exportar_json"))
    assert resp.status_code == 403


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
    from agente_runtime.models import AgentSession, AgentTemplate
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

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
    from agente_runtime.models import AgentSession, AgentTemplate
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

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
    resp = client.get(
        reverse("auditoria:dashboard"),
        {
            "agente": "",
            "departamento": "",
            "status": "COMPLETED",
            "dias": 7,
        },
    )
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Dashboard de Auditoria" in html


@pytest.mark.django_db
def test_dashboard_auditoria_mostra_execucoes_pendentes_de_aprovacao():
    """O painel executivo deve mostrar aprovações pendentes do broker de execução local."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    tenant, dept = criar_empresa()
    user = criar_usuario("supervisor", dept, username="sup")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-auditoria-01",
        name="PC Auditoria",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Arquivo crítico",
        scope_type="local",
        resource_id="local-auditoria-01",
        path="/srv/empresa/financeiro/critico",
        allowed_departments=[dept.name],
        allowed_actions=["write"],
        allow_read=True,
        allow_write=True,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept,
        machine=machine,
        action="write",
        decision="require_approval",
        risk_level="high",
    )
    ExecutionBroker().dispatch(
        tenant=tenant,
        user=user,
        department=dept,
        machine=machine,
        action="write",
        resource_scope=scope,
        payload={"arquivo": "balanco.xlsx"},
    )

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:dashboard"))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Aprovacoes Pendentes" in html
    assert "write" in html


@pytest.mark.django_db
def test_dashboard_auditoria_exibe_pedidos_execucao_pendentes_por_departamento():
    """A auditoria deve mostrar a fila por departamento e recurso em andamento."""
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    tenant, dept = criar_empresa()
    user = criar_usuario("supervisor", dept, username="sup")
    machine = MachineInstance.objects.create(
        tenant=tenant,
        user=user,
        instance_key="pc-auditoria-02",
        name="PC Auditoria 2",
    )
    scope = ResourceScope.objects.create(
        tenant=tenant,
        name="Compartilhamento financeiro",
        scope_type="network_share",
        resource_id="share-fin-02",
        path="\\\\servidor\\financeiro",
        allowed_departments=[dept.name],
        allowed_actions=["write"],
        allow_read=True,
        allow_write=True,
    )
    PolicyRule.objects.create(
        tenant=tenant,
        resource_scope=scope,
        department=dept,
        machine=machine,
        action="write",
        decision="require_approval",
        risk_level="critical",
    )
    ExecutionBroker().dispatch(
        tenant=tenant,
        user=user,
        department=dept,
        machine=machine,
        action="write",
        resource_scope=scope,
        payload={"arquivo": "faturamento.xlsx"},
    )

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("auditoria:dashboard"))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Pedidos de execução pendentes" in html
    assert "Compartilhamento financeiro" in html
    assert "critical" in html.lower()


@pytest.mark.django_db
def test_sessao_grafo_escapa_script_close_no_rotulo():
    """Item 28: conteúdo com </script> não fecha o <script> da página (XSS).

    O nó de output le `SessionIO.conteudo` (texto do agente/usuário). Antes
    da correção o JSON entrava com `|safe` dentro de <script> e o
    `</script>` do conteúdo fechava a tag e injetava HTML.
    """
    import json as json_stdlib

    from agente_runtime.models import AgentSession, AgentTemplate
    from auditoria.models import SessionIO
    from interface_no_code.test_gestao import criar_empresa, criar_usuario

    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup2")

    template = AgentTemplate.objects.create(name="Agente XSS", department=dept)
    sessao = AgentSession.objects.create(
        agent_template=template,
        employee=dept.employees.first(),
        status="COMPLETED",
    )
    SessionIO.objects.create(
        session=sessao,
        turno=0,
        papel="output",
        conteudo="</script><img src=x onerror=alert(1)>",
    )

    client = Client()
    assert client.login(username="sup2", password="admin123")
    resp = client.get(reverse("auditoria:sessao_grafo", args=[sessao.id]))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")

    # o payload não pode aparecer cru nem fechar a tag do script
    assert "</script><img src=x onerror" not in html
    # os dados saem via json_script (bloco application/json id="grafo-nos")
    assert 'id="grafo-nos"' in html
    assert 'id="grafo-arestas"' in html
    # e o JavaScript lê com JSON.parse
    assert 'JSON.parse(document.getElementById("grafo-nos")' in html
    # o conteúdo em si continua presente, só escapado
    bloco = html.split('id="grafo-nos"', 1)[1].split(">", 1)[1].split("</script>", 1)[0]
    assert json_stdlib.loads(bloco)
