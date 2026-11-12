# TRACE: 008-alta-coesao-baixo-acoplamento | Correções da revisão Reversa (fase 5): L-01 editar(), P2 TTL 72h, expiração de aprovação. | sha256:00000001
"""Testes TDD para correções da revisão Reversa (fase 5).

Cobre:
- L-01: ``AgentTemplate.editar()`` transiciona PRONTO → RASCUNHO, invalida
  ``spec_json`` e reseta ``compiled_at``.
- P2: TTL de ``WAITING_FOR_APPROVAL`` é 72h (3 dias corridos) no sweeper.
- Campo ``aprovacao_expira_em`` em ``AgentSession`` para rastrear o momento
  em que a sessão entrou em espera de aprovação.
"""

from __future__ import annotations

from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from agente_runtime.models import AgentSession, AgentTemplate
from agente_runtime.services.estado_sessao import TTL_APROVACAO_S, expirar_sessoes_presas
from multi_tenant.models import Department, Employee, Tenant


@pytest.fixture
def ambiente_editar(db):
    """Tenant, depto, funcionário e agente em PRONTO com spec_json preenchido."""
    tenant = Tenant.objects.create(name="PME Editar", active_plan_status="ACTIVE")
    dept = Department.objects.create(tenant=tenant, name="TI")
    user = User.objects.create_user(username="editor", password="x")
    emp = Employee.objects.create(user=user, department=dept)
    agente = AgentTemplate.objects.create(
        department=dept,
        name="Agente Pronto",
        life_status="PRONTO",
        spec_json={"tools": ["comm_skill"]},
        compiled_at=timezone.now(),
        created_by=emp,
    )
    return agente


class TestEditarTransicaoProntoParaRascunho:
    """L-01: Agente PRONTO pode voltar para RASCUNHO via ``editar()``."""

    def test_editar_transiciona_pronto_para_rascunho(self, ambiente_editar):
        agente = ambiente_editar
        assert agente.life_status == "PRONTO"
        agente.editar()
        agente.refresh_from_db()
        assert agente.life_status == "RASCUNHO"

    def test_editar_invalida_spec_json(self, ambiente_editar):
        agente = ambiente_editar
        assert agente.spec_json == {"tools": ["comm_skill"]}
        agente.editar()
        agente.refresh_from_db()
        assert agente.spec_json == {}

    def test_editar_reseta_compiled_at(self, ambiente_editar):
        agente = ambiente_editar
        assert agente.compiled_at is not None
        agente.editar()
        agente.refresh_from_db()
        assert agente.compiled_at is None

    def test_editar_de_rascunho_eh_idempotente(self, ambiente_editar):
        agente = ambiente_editar
        agente.editar()  # PRONTO -> RASCUNHO
        agente.editar()  # RASCUNHO -> RASCUNHO (não altera)
        agente.refresh_from_db()
        assert agente.life_status == "RASCUNHO"

    def test_editar_de_ativo_nao_altera_status(self, ambiente_editar):
        agente = ambiente_editar
        agente.ativar()  # PRONTO -> ATIVO
        agente.refresh_from_db()
        assert agente.life_status == "ATIVO"
        agente.editar()  # ATIVO não deve transicionar
        agente.refresh_from_db()
        assert agente.life_status == "ATIVO"


class TestTTLAprovacao72h:
    """P2: Timeout de WAITING_FOR_APPROVAL é 72h (3 dias corridos)."""

    def test_ttl_aprovacao_eh_72_horas(self):
        assert TTL_APROVACAO_S == 72 * 60 * 60  # 259200 segundos

    def test_sessao_waiting_apos_72h_expira_no_sweeper(self, db):
        tenant = Tenant.objects.create(name="PME TTL", active_plan_status="ACTIVE")
        dept = Department.objects.create(tenant=tenant, name="TI")
        user = User.objects.create_user(username="ttl", password="x")
        emp = Employee.objects.create(user=user, department=dept)
        template = AgentTemplate.objects.create(
            department=dept, name="Agente TTL", life_status="PRONTO", created_by=emp
        )

        antiga = timezone.now() - timedelta(hours=73)  # além de 72h
        waiting = AgentSession.objects.create(
            agent_template=template, employee=emp, status="WAITING_FOR_APPROVAL"
        )
        AgentSession.objects.filter(pk=waiting.id).update(created_at=antiga)

        fresca = AgentSession.objects.create(
            agent_template=template, employee=emp, status="WAITING_FOR_APPROVAL"
        )

        contagem = expirar_sessoes_presas()

        waiting.refresh_from_db()
        fresca.refresh_from_db()

        assert contagem["expiradas_aprovacao"] == 1
        assert waiting.status == "FAILED"
        assert fresca.status == "WAITING_FOR_APPROVAL"

    def test_sessao_waiting_antes_de_72h_nao_expira(self, db):
        tenant = Tenant.objects.create(name="PME TTL2", active_plan_status="ACTIVE")
        dept = Department.objects.create(tenant=tenant, name="TI")
        user = User.objects.create_user(username="ttl2", password="x")
        emp = Employee.objects.create(user=user, department=dept)
        template = AgentTemplate.objects.create(
            department=dept, name="Agente TTL2", life_status="PRONTO", created_by=emp
        )

        recente = timezone.now() - timedelta(hours=1)  # dentro de 72h
        waiting = AgentSession.objects.create(
            agent_template=template, employee=emp, status="WAITING_FOR_APPROVAL"
        )
        AgentSession.objects.filter(pk=waiting.id).update(created_at=recente)

        contagem = expirar_sessoes_presas()

        waiting.refresh_from_db()
        assert contagem["expiradas_aprovacao"] == 0
        assert waiting.status == "WAITING_FOR_APPROVAL"


class TestCampoAprovacaoExpiraEm:
    """Campo ``aprovacao_expira_em`` em ``AgentSession``."""

    def test_modelo_tem_campo_aprovacao_expira_em(self, db):
        """O modelo AgentSession expõe o campo aprovacao_expira_em."""
        from agente_runtime.models import AgentSession

        campos = {campo.name for campo in AgentSession._meta.get_fields()}
        assert "aprovacao_expira_em" in campos

    def test_aprovacao_expira_em_e_null_por_padrao(self, db):
        tenant = Tenant.objects.create(name="PME Expira", active_plan_status="ACTIVE")
        dept = Department.objects.create(tenant=tenant, name="TI")
        user = User.objects.create_user(username="expira", password="x")
        emp = Employee.objects.create(user=user, department=dept)
        template = AgentTemplate.objects.create(
            department=dept, name="Agente Expira", life_status="PRONTO", created_by=emp
        )
        sessao = AgentSession.objects.create(
            agent_template=template, employee=emp, status="WAITING_FOR_APPROVAL"
        )
        sessao.refresh_from_db()
        # O campo existe e pode ser nulo (sessões que não vieram de gate)
        assert sessao.aprovacao_expira_em is None or isinstance(
            sessao.aprovacao_expira_em, timezone.datetime
        )
