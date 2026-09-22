"""Tasks Celery de execução e retomada de sessões do agente."""

import logging
import time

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
    """Executa a sessao do agente em fila assincrona."""
    t_inicio = time.monotonic()
    try:
        sessao = AgentSession.objects.select_related(
            "employee__department__tenant", "agent_template__department__tenant"
        ).get(pk=sessao_id)
    except AgentSession.DoesNotExist:
        logger.error("Sessao %s nao encontrada.", sessao_id)
        return {"status": "FAILED", "motivo": "sessao_nao_encontrada"}

    short_id = str(sessao_id)[:8]
    agent_name = sessao.agent_template.name
    logger.info(
        "CELERY_INICIO executar_sessao | sessao=%s agente='%s'",
        short_id, agent_name,
    )

    tenant_id = _tenant_da_sessao(sessao)
    if not Gatekeeper.pode_iniciar_sessao(tenant_id):
        sessao.status = "FAILED"
        sessao.save(update_fields=["status"])
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.warning(
            "CELERY_FIM executar_sessao | sessao=%s status=FAILED motivo=tenant_sem_plano duracao=%dms",
            short_id, duracao_ms,
        )
        return {"status": "FAILED", "motivo": "tenant_sem_plano_ou_orcamento"}

    watchdog = ObservadorDeCusto()
    ok, motivo = watchdog.avaliar(sessao)
    if not ok:
        sessao.status = "FAILED"
        sessao.save(update_fields=["status"])
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.warning(
            "CELERY_FIM executar_sessao | sessao=%s status=FAILED motivo=%s duracao=%dms",
            short_id, motivo, duracao_ms,
        )
        return {"status": "FAILED", "motivo": motivo}

    try:
        runtime = registry.construir(sessao.agent_template)
        resultado = runtime.rodar(sessao, mensagem_inicial)
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.info(
            "CELERY_FIM executar_sessao | sessao=%s status=%s turno=%d duracao=%dms",
            short_id, sessao.status, sessao.current_turn, duracao_ms,
        )
        return {
            "status": sessao.status,
            "turno": sessao.current_turn,
            "interrompida": sessao.status == "WAITING_FOR_APPROVAL",
        }
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.exception(
            "CELERY_ERRO executar_sessao | sessao=%s erro=%s duracao=%dms",
            short_id, exc, duracao_ms,
        )
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def retomar_sessao(self, sessao_id, decisao):
    """Retoma sessão congelada em aprovação com a decisão humana.

    `decisao` é um dict no formato `{"aprovado": bool, "motivo": str,
    "edited_payload": dict}` que é entregue ao grafo via `Command(resume=...)`.
    """
    t_inicio = time.monotonic()
    try:
        sessao = AgentSession.objects.get(pk=sessao_id)
    except AgentSession.DoesNotExist:
        logger.warning("CELERY_FIM retomar_sessao | sessao=%s motivo=nao_encontrada", str(sessao_id)[:8])
        return {"status": "FAILED", "motivo": "sessao_nao_encontrada"}
    if sessao.status != "WAITING_FOR_APPROVAL":
        logger.info("CELERY_FIM retomar_sessao | sessao=%s motivo=ignorado_status=%s", str(sessao_id)[:8], sessao.status)
        return {"status": "IGNORADO"}

    short_id = str(sessao_id)[:8]
    logger.info("CELERY_INICIO retomar_sessao | sessao=%s", short_id)

    try:
        runtime = registry.construir(sessao.agent_template)
        resultado = runtime.retomar(sessao, decisao)
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.info(
            "CELERY_FIM retomar_sessao | sessao=%s status=%s turno=%d duracao=%dms",
            short_id, sessao.status, sessao.current_turn, duracao_ms,
        )
        return {
            "status": sessao.status,
            "turno": sessao.current_turn,
            "interrompida": sessao.status == "WAITING_FOR_APPROVAL",
        }
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.exception(
            "CELERY_ERRO retomar_sessao | sessao=%s erro=%s duracao=%dms",
            short_id, exc, duracao_ms,
        )
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def executar_agendamentos():
    """Dispara as rotinas programadas (Celery beat, a cada minuto)."""
    t_inicio = time.monotonic()
    from agente_runtime.agendamento import executar_agendamentos_devidos

    executadas = executar_agendamentos_devidos()
    duracao_ms = int((time.monotonic() - t_inicio) * 1000)
    logger.info(
        "CELERY_FIM executar_agendamentos | execucoes=%d duracao=%dms",
        len(executadas), duracao_ms,
    )
    return {"execucoes": len(executadas)}