"""Tasks Celery de execução e retomada de sessões do agente."""

import logging

from celery import shared_task

from agente_runtime.grafo.registry import registry
from agente_runtime.models import AgentSession
from billing_byok.services.gatekeeper import Gatekeeper
from agente_runtime.seguranca.observador_custo import ObservadorDeCusto

logger = logging.getLogger(__name__)


def _tenant_da_sessao(sessao) -> str | None:
    """Tenant da sessão (funcionário ou, em sessão de sistema, o agente)."""
    if sessao.employee is not None:
        return sessao.employee.department.tenant_id
    return sessao.agent_template.department.tenant_id


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def executar_sessao(self, sessao_id, mensagem_inicial):
    """Executa a sessão do agente em fila assíncrona."""
    try:
        sessao = AgentSession.objects.select_related(
            "employee__department__tenant", "agent_template__department__tenant"
        ).get(pk=sessao_id)
    except AgentSession.DoesNotExist:
        logger.error("Sessão %s não encontrada.", sessao_id)
        return {"status": "FAILED", "motivo": "sessao_nao_encontrada"}

    tenant_id = _tenant_da_sessao(sessao)
    if not Gatekeeper.pode_iniciar_sessao(tenant_id):
        sessao.status = "FAILED"
        sessao.save(update_fields=["status"])
        return {"status": "FAILED", "motivo": "tenant_sem_plano_ou_orcamento"}

    watchdog = ObservadorDeCusto()
    ok, motivo = watchdog.avaliar(sessao)
    if not ok:
        sessao.status = "FAILED"
        sessao.save(update_fields=["status"])
        return {"status": "FAILED", "motivo": motivo}

    try:
        runtime = registry.construir(sessao.agent_template)
        resultado = runtime.rodar(sessao, mensagem_inicial)
        return {
            "status": sessao.status,
            "turno": sessao.current_turn,
            "interrompida": sessao.status == "WAITING_FOR_APPROVAL",
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao executar sessão %s.", sessao_id)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def retomar_sessao(self, sessao_id, decisao):
    """Retoma sessão congelada em aprovação com a decisão humana.

    `decisao` é um dict no formato `{"aprovado": bool, "motivo": str,
    "edited_payload": dict}` que é entregue ao grafo via `Command(resume=...)`.
    """
    try:
        sessao = AgentSession.objects.get(pk=sessao_id)
    except AgentSession.DoesNotExist:
        return {"status": "FAILED", "motivo": "sessao_nao_encontrada"}
    if sessao.status != "WAITING_FOR_APPROVAL":
        return {"status": "IGNORADO"}

    try:
        runtime = registry.construir(sessao.agent_template)
        resultado = runtime.retomar(sessao, decisao)
        return {
            "status": sessao.status,
            "turno": sessao.current_turn,
            "interrompida": sessao.status == "WAITING_FOR_APPROVAL",
        }
    except Exception as exc:  # noqa: BLE001
        logger.exception("Falha ao retomar sessão %s.", sessao_id)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def executar_agendamentos():
    """Dispara as rotinas programadas (Celery beat, a cada minuto)."""
    from agente_runtime.agendamento import executar_agendamentos_devidos

    executadas = executar_agendamentos_devidos()
    return {"execucoes": len(executadas)}