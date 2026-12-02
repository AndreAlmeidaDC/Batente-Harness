# TRACE: 008-alta-coesao-baixo-acoplamento | Auditoria de sessões, decisões e eventos de segurança. | sha256:9ea6a06b
"""Auditoria de sessões, decisões e eventos de segurança.

Gera um relatório final consolidado por sessão, agrupando passos,
decisões de aprovação, eventos de segurança e verificações.
"""

import logging

logger = logging.getLogger(__name__)


class Auditoria:
    """Consolida a trilha de auditoria de uma sessão."""

    @staticmethod
    def relatorio_da_sessao(sessao):
        """Monta o relatório final de uma sessão."""
        return {
            "sessao_id": str(sessao.id),
            "agente": sessao.agent_template.name,
            "funcionario": sessao.employee.user.username,
            "status": sessao.status,
            "turnos": sessao.current_turn,
            "custo_acumulado": str(sessao.accumulated_cost),
            "passos": list(sessao.steps.values("turn", "action", "tool", "status")),
            "aprovacoes": list(
                sessao.approvals.values("action_description", "status", "decided_at")
            ),
            "eventos_de_seguranca": list(
                sessao.security_events.values("event_type", "reason", "severity")
            ),
            "verificacoes": list(
                sessao.verifications.values("artifact_type", "status", "correction_cycles")
            ),
        }

    @staticmethod
    def registrar_passo(sessao, turn, action, tool="", status="done", cost=0):
        """Registra um passo na trilha da sessão."""
        from agente_runtime.models import SessionStep

        SessionStep.objects.create(
            session=sessao, turn=turn, action=action, tool=tool, status=status, cost=cost
        )
        logger.info("Passo registrado na sessão %s: %s", sessao.id, action)
