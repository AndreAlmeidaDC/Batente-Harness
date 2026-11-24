# TRACE: 008-alta-coesao-baixo-acoplamento | Tasks Celery de execução e retomada de sessões do agente. | sha256:69a44edf
"""Tasks Celery de execução e retomada de sessões do agente."""

import logging
import time

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded

from agente_runtime.grafo.registry import registry
from agente_runtime.models import AgentSession
from agente_runtime.seguranca.observador_custo import ObservadorDeCusto
from agente_runtime.services.estado_sessao import expirar_sessoes_presas, finalizar_sessao
from billing_byok.services.gatekeeper import Gatekeeper
from verificacao.servico_proativo import ServicoVerificacaoProativa

logger = logging.getLogger(__name__)

# T126: limite suave para não deixar sessão presa em RUNNING
SOFT_TIME_LIMIT_S = 300


def _tenant_da_sessao(sessao) -> str | None:
    """Tenant da sessão (funcionário ou, em sessão de sistema, o agente)."""
    if sessao.employee is not None:
        return sessao.employee.department.tenant_id
    return sessao.agent_template.department.tenant_id


def _retry_ou_falhar(task, sessao_id, exc, *, origem: str):
    """Retry transitório; ao esgotar, força terminal FAILED (T126/INV-12)."""
    if task.request.retries >= task.max_retries:
        finalizar_sessao(sessao_id, "FAILED", f"retries esgotados em {origem}: {exc}")
        logger.error(
            "CELERY_FIM %s | sessao=%s status=FAILED motivo=retries_esgotados erro=%s",
            origem,
            str(sessao_id)[:8],
            exc,
        )
        return {"status": "FAILED", "motivo": "retries_esgotados", "erro": str(exc)}
    raise task.retry(exc=exc)


@shared_task(
    bind=True,
    max_retries=3,
    default_retry_delay=5,
    soft_time_limit=SOFT_TIME_LIMIT_S,
)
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
        short_id,
        agent_name,
    )

    tenant_id = _tenant_da_sessao(sessao)
    if not Gatekeeper.pode_iniciar_sessao(tenant_id):
        finalizar_sessao(sessao_id, "FAILED", "tenant sem plano ou orçamento")
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.warning(
            "CELERY_FIM executar_sessao | sessao=%s status=FAILED motivo=tenant_sem_plano duracao=%dms",
            short_id,
            duracao_ms,
        )
        return {"status": "FAILED", "motivo": "tenant_sem_plano_ou_orcamento"}

    watchdog = ObservadorDeCusto()
    ok, motivo = watchdog.avaliar(sessao)
    if not ok:
        finalizar_sessao(sessao_id, "FAILED", motivo)
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.warning(
            "CELERY_FIM executar_sessao | sessao=%s status=FAILED motivo=%s duracao=%dms",
            short_id,
            motivo,
            duracao_ms,
        )
        return {"status": "FAILED", "motivo": motivo}

    try:
        runtime = registry.construir(sessao.agent_template)
        _resultado = runtime.rodar(sessao, mensagem_inicial)
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.info(
            "CELERY_FIM executar_sessao | sessao=%s status=%s turno=%d duracao=%dms",
            short_id,
            sessao.status,
            sessao.current_turn,
            duracao_ms,
        )
        return {
            "status": sessao.status,
            "turno": sessao.current_turn,
            "interrompida": sessao.status == "WAITING_FOR_APPROVAL",
        }
    except SoftTimeLimitExceeded:
        finalizar_sessao(sessao_id, "FAILED", f"timeout de {SOFT_TIME_LIMIT_S}s excedido")
        logger.error(
            "CELERY_FIM executar_sessao | sessao=%s status=FAILED motivo=soft_time_limit",
            short_id,
        )
        return {"status": "FAILED", "motivo": "soft_time_limit"}
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.exception(
            "CELERY_ERRO executar_sessao | sessao=%s erro=%s duracao=%dms",
            short_id,
            exc,
            duracao_ms,
        )
        return _retry_ou_falhar(self, sessao_id, exc, origem="executar_sessao")


@shared_task(
    bind=True,
    max_retries=2,
    default_retry_delay=5,
    soft_time_limit=SOFT_TIME_LIMIT_S,
)
def retomar_sessao(self, sessao_id, decisao):
    """Retoma sessão congelada em aprovação com a decisão humana.

    `decisao` é um dict no formato `{"aprovado": bool, "motivo": str,
    "edited_payload": dict}` que é entregue ao grafo via `Command(resume=...)`.

    Idempotente (T125): claim CAS `WAITING_FOR_APPROVAL -> RUNNING` impede
    double-delivery; retry que não encontra a sessão pendente retorna IGNORADO.
    Esgotamento de retries termina em `FAILED` (T126), nunca em WAITING órfã.
    """
    from django.db import transaction

    short_id = str(sessao_id)[:8]
    claimed = False
    try:
        with transaction.atomic():
            sessao = AgentSession.objects.select_for_update().get(pk=sessao_id)
            if sessao.status != "WAITING_FOR_APPROVAL":
                logger.info(
                    "CELERY_FIM retomar_sessao | sessao=%s motivo=ignorado_status=%s",
                    short_id,
                    sessao.status,
                )
                return {"status": "IGNORADO", "motivo": f"status_{sessao.status}"}
            # Claim atômico: só uma retomada concurrent prossegue
            claimed = (
                AgentSession.objects.filter(pk=sessao_id, status="WAITING_FOR_APPROVAL").update(
                    status="RUNNING"
                )
                == 1
            )
            if not claimed:
                logger.info("CELERY_FIM retomar_sessao | sessao=%s motivo=claim_perdido", short_id)
                return {"status": "IGNORADO", "motivo": "claim_perdido"}
            sessao.status = "RUNNING"
            sessao.refresh_from_db()
    except AgentSession.DoesNotExist:
        logger.warning("CELERY_FIM retomar_sessao | sessao=%s motivo=nao_encontrada", short_id)
        return {"status": "FAILED", "motivo": "sessao_nao_encontrada"}

    logger.info("CELERY_INICIO retomar_sessao | sessao=%s", short_id)
    t_inicio = time.monotonic()

    try:
        runtime = registry.construir(sessao.agent_template)
        _resultado = runtime.retomar(sessao, decisao)
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.info(
            "CELERY_FIM retomar_sessao | sessao=%s status=%s turno=%d duracao=%dms",
            short_id,
            sessao.status,
            sessao.current_turn,
            duracao_ms,
        )
        return {
            "status": sessao.status,
            "turno": sessao.current_turn,
            "interrompida": sessao.status == "WAITING_FOR_APPROVAL",
        }
    except SoftTimeLimitExceeded:
        finalizar_sessao(sessao_id, "FAILED", f"timeout de retomada ({SOFT_TIME_LIMIT_S}s)")
        logger.error(
            "CELERY_FIM retomar_sessao | sessao=%s status=FAILED motivo=soft_time_limit",
            short_id,
        )
        return {"status": "FAILED", "motivo": "soft_time_limit"}
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.exception(
            "CELERY_ERRO retomar_sessao | sessao=%s erro=%s duracao=%dms",
            short_id,
            exc,
            duracao_ms,
        )
        if self.request.retries >= self.max_retries:
            # T126: não devolve para WAITING órfã — terminal observável
            finalizar_sessao(sessao_id, "FAILED", f"retries de retomada esgotados: {exc}")
            return {"status": "FAILED", "motivo": "retries_esgotados", "erro": str(exc)}
        # Devolve o claim para permitir retry idempotente da mesma decisão
        if claimed:
            AgentSession.objects.filter(pk=sessao_id, status="RUNNING").update(
                status="WAITING_FOR_APPROVAL"
            )
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=2, default_retry_delay=5)
def executar_agendamentos(self):
    """Dispara as rotinas programadas (Celery beat, a cada minuto)."""
    t_inicio = time.monotonic()
    from agente_runtime.agendamento import executar_agendamentos_devidos

    executadas = executar_agendamentos_devidos()
    duracao_ms = int((time.monotonic() - t_inicio) * 1000)
    logger.info(
        "CELERY_FIM executar_agendamentos | execucoes=%d duracao=%dms",
        len(executadas),
        duracao_ms,
    )
    return {"execucoes": len(executadas)}


@shared_task(bind=True)
def expirar_sessoes(self):
    """Sweeper beat (T126): sessões presas em não-terminal viram FAILED."""
    t_inicio = time.monotonic()
    contagem = expirar_sessoes_presas()
    duracao_ms = int((time.monotonic() - t_inicio) * 1000)
    logger.info(
        "CELERY_FIM expirar_sessoes | expiradas=%d presas=%d duracao=%dms",
        contagem.get("expiradas_aprovacao", 0),
        contagem.get("presas_running", 0),
        duracao_ms,
    )
    return contagem


@shared_task(bind=True, max_retries=2, default_retry_delay=10)
def varrer_verificacao_proativa(self):
    """Task Celery periódica: varre sessões ativas e dispara verificações proativas.

    Inspirado em Claude Code/Codex: monitora sessões RUNNING/WAITING_FOR_APPROVAL
    e injeta feedback de correção quando qualidade, PII, custo ou compliance
    estão abaixo do esperado.
    """
    t_inicio = time.monotonic()
    try:
        servico = ServicoVerificacaoProativa()
        resultado = servico.varrer_sessoes_ativas()
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.info(
            "CELERY_FIM varrer_verificacao_proativa | sessoes=%d verificacoes=%d duracao=%dms",
            resultado.get("sessoes_varridas", 0),
            resultado.get("verificacoes_disparadas", 0),
            duracao_ms,
        )
        return resultado
    except Exception as exc:  # noqa: BLE001
        duracao_ms = int((time.monotonic() - t_inicio) * 1000)
        logger.exception(
            "CELERY_ERRO varrer_verificacao_proativa | erro=%s duracao=%dms",
            exc,
            duracao_ms,
        )
        if self.request.retries >= self.max_retries:
            return {"status": "FAILED", "motivo": str(exc)}
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def task_polling_email(self) -> dict:
    """Task Celery: faz polling de e-mails em todas as EmailConfig ativas.

    Conecta em servidores IMAP via SSL, lê e-mails não lidos, aplica filtros
    de gatilho e dispara os agendamentos compatíveis.

    Returns:
        Dicionário com estatísticas da execução.
    """
    from agente_runtime.services.polling_email_task import task_polling_email as _task_polling_email

    return _task_polling_email()
