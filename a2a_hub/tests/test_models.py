# TRACE: 008-alta-coesao-baixo-acoplamento | Testes dos models do A2A Hub. | sha256:8d80bc6e
"""Testes dos models do A2A Hub."""

import pytest
from django.db import IntegrityError

from a2a_hub.models import A2aAgentCard, A2aConnector, A2aDelegationLog


@pytest.fixture
def tenant(db):
    from multi_tenant.models import Tenant

    return Tenant.objects.create(name="Tenant Teste")


@pytest.fixture
def department(db, tenant):
    from multi_tenant.models import Department

    return Department.objects.create(tenant=tenant, name="Depto Teste")


@pytest.fixture
def agent_card(db, tenant, department):
    return A2aAgentCard.objects.create(
        tenant=tenant,
        department=department,
        nome="Agente de Teste",
        descricao="Um agente para testes",
        card_type="local",
        endpoint_url="http://localhost:9999/a2a",
        skills_json=[
            {"id": "teste", "name": "Teste", "description": "Skill teste", "tags": ["teste"]}
        ],
    )


@pytest.mark.django_db
class TestA2aAgentCard:
    def test_criacao(self, agent_card):
        assert agent_card.pk is not None
        assert agent_card.nome == "Agente de Teste"
        assert agent_card.is_active is True
        assert agent_card.health_status == "unknown"

    def test_str(self, agent_card):
        assert "Agente de Teste" in str(agent_card)
        assert "Local" in str(agent_card)

    def test_externa(self, db, tenant, department):
        card = A2aAgentCard.objects.create(
            tenant=tenant,
            department=department,
            nome="Externo",
            card_type="externa",
            card_url="https://example.com/.well-known/agent-card.json",
        )
        assert card.card_type == "externa"
        assert "Externa" in str(card)

    def test_skills_json(self, agent_card):
        assert len(agent_card.skills_json) == 1
        assert agent_card.skills_json[0]["id"] == "teste"

    def test_ordering(self, db, tenant, department):
        A2aAgentCard.objects.create(tenant=tenant, department=department, nome="Zulu")
        A2aAgentCard.objects.create(tenant=tenant, department=department, nome="Alpha")
        cards = list(A2aAgentCard.objects.filter(tenant=tenant).values_list("nome", flat=True))
        assert cards == ["Alpha", "Zulu"]


@pytest.mark.django_db
class TestA2aConnector:
    def test_criacao(self, db, tenant, department, agent_card):
        conn = A2aConnector.objects.create(
            tenant=tenant,
            department=department,
            name="Conexao Teste",
            agent_card=agent_card,
        )
        assert conn.pk is not None
        assert conn.is_active is True

    def test_str(self, db, tenant, department, agent_card):
        conn = A2aConnector.objects.create(
            tenant=tenant,
            department=department,
            name="Minha Conexao",
            agent_card=agent_card,
        )
        assert "Minha Conexao" in str(conn)
        assert "Agente de Teste" in str(conn)

    def test_unique_together(self, db, tenant, department, agent_card):
        A2aConnector.objects.create(
            tenant=tenant,
            department=department,
            name="Primeira",
            agent_card=agent_card,
        )
        with pytest.raises(IntegrityError):
            A2aConnector.objects.create(
                tenant=tenant,
                department=department,
                name="Segunda",
                agent_card=agent_card,
            )


@pytest.mark.django_db
class TestA2aDelegationLog:
    def test_criacao(self, db, agent_card):
        log = A2aDelegationLog.objects.create(
            agent_card=agent_card,
            operacao="SendMessage",
            status="ok",
            duration_ms=150,
            message_text="Teste de delegacao",
        )
        assert log.pk is not None
        assert log.duration_ms == 150

    def test_str(self, db, agent_card):
        log = A2aDelegationLog.objects.create(
            agent_card=agent_card,
            operacao="GetTask",
            status="failed",
            duration_ms=50,
        )
        s = str(log)
        assert "Consultar" in s
        assert "Falha" in s

    def test_ordering(self, db, agent_card):
        A2aDelegationLog.objects.create(
            agent_card=agent_card, operacao="SendMessage", status="ok", duration_ms=10
        )
        A2aDelegationLog.objects.create(
            agent_card=agent_card, operacao="GetTask", status="ok", duration_ms=20
        )
        logs = list(A2aDelegationLog.objects.all().values_list("duration_ms", flat=True))
        assert logs == [20, 10]
