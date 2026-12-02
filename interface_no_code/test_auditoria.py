# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da auditoria por agente (T042): custo atribuído ao agente e página. | sha256:0f016254
"""Testes da auditoria por agente (T042): custo atribuído ao agente e página."""

import pytest
from django.test import Client
from django.urls import reverse

from agente_runtime.auditoria.registro import registrar_custo, registrar_uso_llm
from agente_runtime.models import AgentSession, AgentTemplate, CustoRecurso
from ferramentas.models import ToolCallLog

from .test_gestao import criar_empresa, criar_usuario


@pytest.mark.django_db
def test_registrar_custo_atribui_agent_template_pela_sessao():
    """Sem agent_template explícito, o custo herda o agente da sessão."""
    _, dept = criar_empresa()
    agente = AgentTemplate.objects.create(department=dept, name="Comercial")
    user = criar_usuario("funcionario", dept, username="cli")
    sessao = AgentSession.objects.create(
        agent_template=agente, employee=user.employee, status="RUNNING"
    )

    registrar_custo(
        tenant_id=str(dept.tenant_id),
        department_id=str(dept.id),
        session=sessao,
        momento="execucao",
        recurso="tool",
        quantidade=1,
        unidade="chamada",
        custo=0.5,
    )

    registro = CustoRecurso.objects.get(session=sessao)
    assert registro.agent_template_id == agente.id


@pytest.mark.django_db
def test_registrar_uso_llm_atribui_agent_template():
    """A chamada de LLM vira custo vinculado ao agente da sessão."""
    _, dept = criar_empresa()
    agente = AgentTemplate.objects.create(department=dept, name="Atendente")
    user = criar_usuario("funcionario", dept, username="cli")
    sessao = AgentSession.objects.create(
        agent_template=agente, employee=user.employee, status="RUNNING"
    )

    registrar_uso_llm(
        session=sessao,
        turn=1,
        no="agente",
        tenant_id=str(dept.tenant_id),
        department_id=str(dept.id),
        provider="openai",
        modelo="gpt-4o-mini",
        prompt_tokens=10,
        completion_tokens=5,
        custo=0.001,
    )

    custo = CustoRecurso.objects.get(session=sessao, recurso="llm")
    assert custo.agent_template_id == agente.id
    assert custo.modelo == "gpt-4o-mini"


@pytest.mark.django_db
def test_pagina_auditoria_mostra_trace_custos_e_tools():
    _, dept = criar_empresa()
    criar_usuario("supervisor", dept, username="sup")
    agente = AgentTemplate.objects.create(department=dept, name="Financeiro", life_status="ATIVO")
    user = criar_usuario("funcionario", dept, username="cli")
    sessao = AgentSession.objects.create(
        agent_template=agente, employee=user.employee, status="COMPLETED"
    )
    registrar_uso_llm(
        session=sessao,
        turn=1,
        no="agente",
        tenant_id=str(dept.tenant_id),
        department_id=str(dept.id),
        provider="openai",
        modelo="gpt-4o-mini",
        prompt_tokens=100,
        completion_tokens=50,
        custo=0.01,
    )
    ToolCallLog.objects.create(
        session=sessao,
        tool_name="analise_sql",
        args={"sql": "select 1"},
        result_summary="1 linha",
        status="done",
    )

    client = Client()
    assert client.login(username="sup", password="admin123")
    resp = client.get(reverse("interface_no_code:auditoria_agente", args=[agente.id]))
    assert resp.status_code == 200
    html = resp.content.decode("utf-8")
    assert "Financeiro" in html
    assert "analise_sql" in html
    assert "gpt-4o-mini" in html or "LLM" in html


@pytest.mark.django_db
def test_pagina_auditoria_negada_sem_papel():
    _, dept = criar_empresa()
    criar_usuario("funcionario", dept, username="cli")
    agente = AgentTemplate.objects.create(department=dept, name="Financeiro")
    client = Client()
    assert client.login(username="cli", password="admin123")
    resp = client.get(reverse("interface_no_code:auditoria_agente", args=[agente.id]))
    assert resp.status_code == 403
