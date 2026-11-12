# TRACE: 008-alta-coesao-baixo-acoplamento | Testes da tela de tarefas rotineiras (T044): criação, página e gatilhos. | sha256:3fffe99e
"""Testes da tela de tarefas rotineiras (T044): criação, página e gatilhos."""

import pytest
from django.test import Client
from django.urls import reverse

from agente_runtime.models import Agendamento, AgentTemplate

from .test_gestao import criar_empresa, criar_usuario


@pytest.mark.django_db
def test_pagina_tarefas_rotineiras_renderiza():
    _, dept = criar_empresa()
    agente = AgentTemplate.objects.create(department=dept, name="Comercial", life_status="ATIVO")
    criar_usuario("supervisor", dept, username="sup")
    client = Client()
    assert client.login(username="sup", password="admin123")

    resp = client.get(reverse("interface_no_code:agendamentos_agente", args=[agente.id]))
    assert resp.status_code == 200
    conteudo = resp.content.decode()
    assert "Tarefas Rotineiras" in conteudo
    assert "Nenhuma tarefa criada ainda." in conteudo


@pytest.mark.django_db
def test_criar_tarefa_temporizador():
    _, dept = criar_empresa()
    agente = AgentTemplate.objects.create(department=dept, name="Comercial", life_status="ATIVO")
    criar_usuario("supervisor", dept, username="sup")
    client = Client()
    assert client.login(username="sup", password="admin123")

    resp = client.post(
        reverse("interface_no_code:agendamento_novo", args=[agente.id]),
        {
            "nome": "Resumo de vendas",
            "gatilho_tipo": "CRON",
            "dias_semana": ["1", "2", "3", "4", "5"],
            "hora": "9",
            "minuto": "30",
            "prompt": "Reúna as vendas de ontem.",
        },
    )
    assert resp.status_code == 302
    tarefa = Agendamento.objects.get(agent_template=agente, nome="Resumo de vendas")
    assert tarefa.gatilho_tipo == "CRON"
    assert tarefa.dias == ["1", "2", "3", "4", "5"]
    assert tarefa.hora == 9
    assert tarefa.minuto == 30
    assert tarefa.next_run_at is not None
    assert tarefa.crontab_gerado.startswith("30 9 * * ")


@pytest.mark.django_db
def test_criar_tarefa_gatilho_email():
    _, dept = criar_empresa()
    agente = AgentTemplate.objects.create(department=dept, name="Comercial", life_status="ATIVO")
    criar_usuario("supervisor", dept, username="sup")
    client = Client()
    assert client.login(username="sup", password="admin123")

    resp = client.post(
        reverse("interface_no_code:agendamento_novo", args=[agente.id]),
        {
            "nome": "Triagem de faturas",
            "gatilho_tipo": "EMAIL",
            "remetente_contem": "@fornecedor.com",
            "assunto_contem": "Fatura",
            "prompt": "Classifique a fatura recebida.",
        },
    )
    assert resp.status_code == 302
    tarefa = Agendamento.objects.get(agent_template=agente, nome="Triagem de faturas")
    assert tarefa.gatilho_tipo == "EMAIL"
    assert tarefa.gatilho_config["remetente_contem"] == "@fornecedor.com"
    assert tarefa.next_run_at is None


@pytest.mark.django_db
def test_ciclo_vida_reativa_apos_desativar():
    _, dept = criar_empresa()
    agente = AgentTemplate.objects.create(department=dept, name="Comercial", life_status="ATIVO")
    criar_usuario("supervisor", dept, username="sup")
    client = Client()
    assert client.login(username="sup", password="admin123")

    client.post(reverse("interface_no_code:status_agente", args=[agente.id, "desativar"]))
    agente.refresh_from_db()
    assert agente.life_status == "DESATIVADO"

    resp = client.post(reverse("interface_no_code:status_agente", args=[agente.id, "ativar"]))
    assert resp.status_code == 302
    agente.refresh_from_db()
    assert agente.life_status == "ATIVO"
    assert agente.is_active is True
