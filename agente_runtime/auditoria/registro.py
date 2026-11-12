# TRACE: 008-alta-coesao-baixo-acoplamento | `registrar_uso_llm`, `registrar_evento`, `registrar_custo` | sha256:6dc020be
"""Registro de eventos de rastreio e medição de custo.

Toda ação do grafo (nó, LLM, ferramenta, MCP, gate, aprovação, verificação)
gera um `AgentTraceEvent` e, quando consome recurso, um `CustoRecurso`.
Juntos formam a trilha auditável e a base da medição de custo por agente.
"""

from __future__ import annotations

import logging

from agente_runtime.models import AgentTraceEvent, CustoRecurso

logger = logging.getLogger(__name__)


def registrar_evento(
    *,
    session,
    turn: int,
    tipo: str,
    no: str = "",
    detalhe: dict | None = None,
    custo: float = 0,
    duracao_ms: int | None = None,
) -> AgentTraceEvent:
    """Registra um evento de rastreio da sessão."""
    evento = AgentTraceEvent.objects.create(
        session=session,
        turn=turn,
        tipo=tipo,
        no=no,
        detalhe=detalhe or {},
        custo=custo,
        duracao_ms=duracao_ms,
    )
    logger.debug("Evento %s no turno %s de %s", tipo, turn, session.id)
    return evento


def registrar_custo(
    *,
    tenant_id: str,
    department_id: str | None = None,
    agent_template=None,
    session=None,
    momento: str,
    recurso: str,
    provedor: str = "",
    modelo: str = "",
    quantidade: float = 0,
    unidade: str = "",
    custo: float = 0,
    evento=None,
) -> CustoRecurso:
    """Registra o custo de um recurso consumido (criação, ativação ou execução).

    Quando ``agent_template`` não é informado mas a sessão pertence a um
    agente, o custo é atribuído automaticamente a esse agente (auditoria
    por agente).
    """
    if agent_template is None and session is not None:
        agent_template = session.agent_template
    registro = CustoRecurso.objects.create(
        tenant_id=tenant_id,
        department_id=department_id,
        agent_template=agent_template,
        session=session,
        momento=momento,
        recurso=recurso,
        provedor=provedor,
        modelo=modelo,
        quantidade=quantidade,
        unidade=unidade,
        custo=custo,
        evento=evento,
    )
    logger.debug("Custo %s/%s de %.6f registrado para %s", momento, recurso, custo, tenant_id)
    try:
        # T147: espelho do gasto mensal p/ admin; o gate relê a soma real.
        from billing_byok.services.orcamento import sincronizar_gasto_mensal

        sincronizar_gasto_mensal(tenant_id)
    except Exception:  # noqa: BLE001
        logger.exception("Falha ao sincronizar gasto mensal do tenant %s", tenant_id)
    return registro


def registrar_uso_llm(
    *,
    session,
    turn: int,
    no: str,
    tenant_id: str,
    department_id: str | None,
    provider: str,
    modelo: str,
    prompt_tokens: int,
    completion_tokens: int,
    custo: float,
    detalhe: dict | None = None,
) -> tuple[AgentTraceEvent, CustoRecurso]:
    """Registra evento + custo de uma chamada de LLM (padrão Red Hat: custo no traço)."""
    uso = {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": prompt_tokens + completion_tokens,
    }
    if detalhe:
        uso.update(detalhe)
    evento = registrar_evento(
        session=session,
        turn=turn,
        tipo="llm",
        no=no,
        detalhe=uso,
        custo=custo,
    )
    registro = registrar_custo(
        tenant_id=tenant_id,
        department_id=department_id,
        session=session,
        momento="execucao",
        recurso="llm",
        provedor=provider,
        modelo=modelo,
        quantidade=prompt_tokens + completion_tokens,
        unidade="tokens",
        custo=custo,
        evento=evento,
    )
    return evento, registro


def registrar_criacao_agente(*, tenant_id, department_id, agent_template, custo=0):
    """Registra o custo de criação do agente (provisionamento inicial)."""
    return registrar_custo(
        tenant_id=tenant_id,
        department_id=department_id,
        agent_template=agent_template,
        momento="criacao",
        recurso="llm",
        unidade="tokens",
        quantidade=0,
        custo=custo,
    )


def registrar_ativacao_agente(
    *, tenant_id, department_id, agent_template, recurso="sandbox", custo=0
):
    """Registra o custo de ativação/provisionamento do agente."""
    return registrar_custo(
        tenant_id=tenant_id,
        department_id=department_id,
        agent_template=agent_template,
        momento="ativacao",
        recurso=recurso,
        unidade="unidade",
        quantidade=1,
        custo=custo,
    )


__all__ = [
    "registrar_evento",
    "registrar_custo",
    "registrar_uso_llm",
    "registrar_criacao_agente",
    "registrar_ativacao_agente",
]
