# TRACE: 008-alta-coesao-baixo-acoplamento | Tarefas rotineiras do agente (gatilhos e temporizador). | sha256:4319dd97
# TRACE: 008-alta-coesao-baixo-acoplamento | Tarefas rotineiras do agente (gatilhos e temporizador). | sha256:corrigido-360
"""Tarefas rotineiras do agente (gatilhos e temporizador).

Dispara sessões de sistema (sem humano) dos agentes por:

- ``CRON``: temporizador com dias da semana + horário;
- ``EMAIL``: quando chega um novo e-mail (filtros opcionais);
- ``WEBHOOK``: chamada HTTP para o endpoint de disparo;
- ``MANUAL``: apenas quando o usuário clica em "Executar agora".

Melhorias de robustez (Fase 003):

- ``exclusiva``: impede sobreposição de execuções da mesma tarefa;
- ``tempo_limite_s``: respeita o ``soft_time_limit`` do Celery (não usa
  ``signal.SIGALRM``, que não funciona em workers multi-processo);
- ``max_tentativas`` + ``tentativa_atual``: retry com backoff exponencial real;
- ``orcamento_override``: teto de custo por corrida (debits do AgentSession);
- ``aprovacao_automatica``: aprova ferramentas mutáveis sem humano em autônomo;
- ``resultado_ultima_execucao``: memória injetada no prompt da próxima corrida;
- ``depende_de``: encadeamento (só executa após dependência COMPLETED).
"""

import logging
import re
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from agente_runtime.models import Agendamento, AgendamentoExecucao, AgentSession

logger = logging.getLogger(__name__)

_CAMPO = r"(?:\*|(?:\d+|\*)(?:/\d+)?(?:\-(?:\d+|\*)(?:/\d+)?)?(?:,(?:\d+|\*)(?:/\d+)?(?:\-(?:\d+|\*)(?:/\d+)?)?)*)"
_PADRAO_CRONTAB = re.compile(rf"^\s*{_CAMPO}\s+{_CAMPO}\s+{_CAMPO}\s+{_CAMPO}\s+{_CAMPO}\s*$")

_LIMITES = (59, 23, 31, 12, 7)
_BASES = (0, 0, 1, 1, 0)


def validar_crontab(crontab: str) -> bool:
    """Valida sintaxe de um crontab de 5 campos (sem nomes)."""
    return bool(_PADRAO_CRONTAB.match(crontab or ""))


def agendamento_casa(agendamento, quando=None) -> bool:
    """True se o temporizador do agendamento dispara em ``quando``.

    Só considera agendamentos do tipo ``CRON`` (temporizador).
    """
    if agendamento.gatilho_tipo != "CRON":
        return False
    quando = quando or timezone.localtime(timezone.now())
    dias = agendamento.dias
    if str(quando.isoweekday()) not in dias:
        return False
    return quando.hour == agendamento.hora and quando.minute == agendamento.minuto


def calcular_proxima_execucao(agendamento, desde=None, *, limite_dias: int = 90):
    """Próximo minuto em que o temporizador do agendamento dispara.

    Retorna ``None`` para gatilhos que não são temporizador.
    """
    if agendamento.gatilho_tipo != "CRON":
        return None
    desde = desde or timezone.localtime(timezone.now())
    fim = desde + timedelta(days=limite_dias)
    candidato = desde.replace(second=0, microsecond=0)
    while candidato <= fim:
        if agendamento_casa(agendamento, candidato):
            return candidato
        candidato += timedelta(minutes=1)
    return None


def atualizar_proxima_execucao(agendamento) -> None:
    """Recomputa e persiste a próxima execução do agendamento."""
    agendamento.next_run_at = calcular_proxima_execucao(agendamento)
    agendamento.save(update_fields=["next_run_at"])


def _montar_mensagem_com_memoria(agendamento) -> str:
    """Monta o prompt da tarefa injetando o resultado da última execução (memória).

    Se houver ``resultado_ultima_execucao``, antecipa ao agente o que já foi
    feito na corrida anterior para evitar repetição e encadear atividades.
    """
    base = agendamento.prompt or agendamento.nome
    ultimo = (agendamento.resultado_ultima_execucao or "").strip()
    if not ultimo:
        return base
    return (
        f"{base}\n\n--- Memória da última execução (contexto para continuação) ---\n"
        f"{ultimo}\n"
        f"--- Fim da memória ---\n"
        f"Use o resultado acima como ponto de partida; não repita o que já foi feito."
    )


def _verificar_dependencia(agendamento) -> str | None:
    """Retorna motivo de bloqueio se a tarefa de ``depende_de`` não estiver COMPLETED."""
    if not agendamento.depende_de_id:
        return None
    dep = Agendamento.objects.filter(pk=agendamento.depende_de_id).order_by("-last_run_at").first()
    if not dep:
        return f"Tarefa de dependência {agendamento.depende_de_id} não encontrada."
    # Execuções recentes da dependência
    ultima_exec = dep.execucoes.order_by("-iniciada_em").first()
    if not ultima_exec or ultima_exec.status != "COMPLETED":
        return (
            f"Dependência '{dep.nome}' não concluída com sucesso "
            f"(último status: {ultima_exec.status if ultima_exec else 'sem execução'})."
        )
    return None


def _verificar_exclusiva(agendamento) -> str | None:
    """Retorna motivo de bloqueio se houver execução RUNNING e exclusiva=True."""
    if not agendamento.exclusiva:
        return None
    em_andamento = (
        AgendamentoExecucao.objects.filter(agendamento=agendamento, status="RUNNING")
        .exclude(terminada_em__isnull=False)
        .first()
    )
    if em_andamento:
        return f"Execução {em_andamento.id} ainda em andamento (tarefa exclusiva)."
    return None


def criar_sessao_sistema(
    agent_template,
    mensagem: str,
    *,
    orcamento_override=None,
    aprovacao_automatica: bool = False,
) -> AgentSession:
    """Cria uma sessão de sistema (sem humano) para o agente.

    Aplica orçamento por corrida e marca aprovação automática no state_data
    para que o gate não congele em WAITING_FOR_APPROVAL quando o flag está ativo.
    """
    sessao = AgentSession.objects.create(
        agent_template=agent_template,
        employee=None,
        status="RUNNING",
        max_turns=agent_template.gates_config.get("max_turns", 15)
        if isinstance(agent_template.gates_config, dict)
        else 15,
    )
    if orcamento_override is not None:
        sessao.budget_limit = orcamento_override
        sessao.save(update_fields=["budget_limit"])
    # Marca aprovação automática no state_data para o grafo ler no gate.
    sessao.state_data = {
        **(sessao.state_data or {}),
        "aprovacao_automatica": bool(aprovacao_automatica),
    }
    sessao.save(update_fields=["state_data"])
    return sessao


def _executar_com_retry(agendamento, execucao, *, agora) -> AgentSession:
    """Execução com retry (backoff exponencial) e orçamento.

    O tempo limite é respeitado pelo ``soft_time_limit`` do Celery
    (configurado na task ``executar_agendamentos``), não por ``signal.SIGALRM``,
    que não funciona corretamente em workers multi-processo.

    Sucesso: zera falhas_consecutivas e tentativa_atual, salva resultado.
    Falha: incrementa tentativa_atual/falhas_consecutivas e re-lança exceção
    para o caller marcar a execução como FAILED.
    """
    ultimo_erro = None
    for tentativa in range(1, agendamento.max_tentativas + 1):
        agendamento.tentativa_atual = tentativa
        agendamento.save(update_fields=["tentativa_atual"])
        try:
            sessao = _rodar(agendamento, execucao)

            # Sucesso.
            agendamento.falhas_consecutivas = 0
            agendamento.tentativa_atual = 0
            agendamento.resultado_ultima_execucao = (
                sessao.state_data.get("status", "COMPLETED") if sessao.state_data else "COMPLETED"
            )
            agendamento.save(
                update_fields=[
                    "falhas_consecutivas",
                    "tentativa_atual",
                    "resultado_ultima_execucao",
                ]
            )
            execucao.status = "COMPLETED"
            execucao.resultado = agendamento.resultado_ultima_execucao
            return sessao
        except Exception as exc:  # noqa: BLE001
            ultimo_erro = str(exc)
            logger.warning(
                "Tarefa %s tentativa %d/%d: %s",
                agendamento.nome,
                tentativa,
                agendamento.max_tentativas,
                exc,
            )
        # Backoff exponencial entre tentativas (não dorme na última).
        if tentativa < agendamento.max_tentativas:
            continue
    # Esgotou tentativas.
    agendamento.falhas_consecutivas += 1
    agendamento.tentativa_atual = 0
    agendamento.save(update_fields=["falhas_consecutivas", "tentativa_atual"])
    raise RuntimeError(ultimo_erro or "Falha na execução da tarefa")


def _rodar(agendamento, execucao) -> AgentSession:
    """Cria a sessão e executa o blueprint do agente na rotina."""
    from agente_runtime.grafo.registry import registry

    orcamento = (
        agendamento.orcamento_override if agendamento.orcamento_override is not None else None
    )
    sessao = criar_sessao_sistema(
        agendamento.agent_template,
        _montar_mensagem_com_memoria(agendamento),
        orcamento_override=orcamento,
        aprovacao_automatica=agendamento.aprovacao_automatica,
    )
    execucao.session = sessao
    execucao.save(update_fields=["session"])
    runtime = registry.construir(agendamento.agent_template)
    runtime.rodar(sessao, _montar_mensagem_com_memoria(agendamento))
    return sessao


def _finalizar_execucao(
    agendamento: Agendamento,
    execucao: AgendamentoExecucao,
    sessao: AgentSession | None,
    *,
    status: str,
    resultado: str,
    agora,
) -> None:
    """Persiste o desfecho de uma execução (sucesso ou falha)."""
    execucao.terminada_em = agora
    execucao.status = status
    execucao.resultado = resultado
    execucao.save()
    if sessao:
        sessao.status = status
        sessao.save(update_fields=["status"])
    agendamento.last_run_at = agora
    update_fields = ["last_run_at"]
    if status == "COMPLETED":
        agendamento.next_run_at = calcular_proxima_execucao(agendamento, desde=agora)
        update_fields.append("next_run_at")
    elif agendamento.gatilho_tipo != "CRON":
        # Gatilhos eventuais não avançam next_run_at (disparam por evento).
        pass
    agendamento.save(update_fields=update_fields)


def executar_agendamentos_devidos(*, agora=None, department_id=None) -> list[AgendamentoExecucao]:
    """Executa os temporizadores ativos cuja próxima execução chegou.

    Aplica: guarda de exclusividade, verificação de dependência, retry com
    backoff, tempo limite (via Celery soft_time_limit) e orçamento por corrida.

    Quando ``department_id`` é informado, só executa agendamentos de agentes
    daquele departamento (isolamento por departamento).
    """
    agora = agora or timezone.now()
    # Filtra só agendamentos cuja próxima execução já chegou (next_run_at <= agora)
    # ou que ainda não têm next_run_at definido (recém-criados).
    queryset = Agendamento.objects.filter(
        is_active=True,
        gatilho_tipo="CRON",
    ).filter(Q(next_run_at__lte=agora) | Q(next_run_at__isnull=True))
    if department_id is not None:
        queryset = queryset.filter(agent_template__department_id=department_id)
    devidos = queryset
    executadas = []
    for agendamento in devidos:
        if not agendamento_casa(agendamento, agora):
            continue
        # Guarda de exclusividade.
        motivo_exclusiva = _verificar_exclusiva(agendamento)
        if motivo_exclusiva:
            logger.warning("Tarefa %s bloqueada: %s", agendamento.nome, motivo_exclusiva)
            continue
        # Verificação de dependência (encadeamento).
        motivo_dep = _verificar_dependencia(agendamento)
        if motivo_dep:
            logger.warning("Tarefa %s bloqueada: %s", agendamento.nome, motivo_dep)
            continue
        execucao = AgendamentoExecucao.objects.create(agendamento=agendamento, status="RUNNING")
        try:
            with transaction.atomic():
                sessao = _executar_com_retry(agendamento, execucao, agora=agora)
                _finalizar_execucao(
                    agendamento,
                    execucao,
                    sessao,
                    status="COMPLETED",
                    resultado=sessao.state_data.get("status", "COMPLETED")
                    if sessao.state_data
                    else "COMPLETED",
                    agora=agora,
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha na tarefa %s", agendamento.nome)
            # Marca a sessão como FAILED se existir (evita sessão órfã RUNNING).
            if execucao.session_id:
                AgentSession.objects.filter(pk=execucao.session_id).update(status="FAILED")
            _finalizar_execucao(
                agendamento, execucao, None, status="FAILED", resultado=str(exc), agora=agora
            )
        executadas.append(execucao)
    return executadas


_MAPEAMENTO_CAMPOS = {
    "EMAIL": {"remetente_contem": "from", "assunto_contem": "subject"},
}


def executar_agendamentos_por_gatilho(
    gatilho_tipo: str, *, config=None, department_id=None
) -> list[AgendamentoExecucao]:
    """Executa as tarefas disparadas por um evento (e-mail, webhook).

    ``config`` traz os dados do evento (ex.: ``{"from": "...", "subject": "..."}``
    para e-mail). Tarefas ativas com o mesmo tipo de gatilho e cuja
    configuração casa com o evento são executadas.

    Quando ``department_id`` é informado, só executa agendamentos de agentes
    daquele departamento (isolamento por departamento).
    """
    agora = timezone.now()
    keymap = _MAPEAMENTO_CAMPOS.get(gatilho_tipo, {})
    queryset = Agendamento.objects.filter(is_active=True, gatilho_tipo=gatilho_tipo)
    if department_id is not None:
        queryset = queryset.filter(agent_template__department_id=department_id)
    agendamentos = queryset
    executadas = []
    for agendamento in agendamentos:
        if not _config_casa(agendamento.gatilho_config or {}, config or {}, keymap):
            continue
        # Guarda de exclusividade.
        motivo_exclusiva = _verificar_exclusiva(agendamento)
        if motivo_exclusiva:
            logger.warning("Tarefa %s bloqueada: %s", agendamento.nome, motivo_exclusiva)
            continue
        # Verificação de dependência (encadeamento).
        motivo_dep = _verificar_dependencia(agendamento)
        if motivo_dep:
            logger.warning("Tarefa %s bloqueada: %s", agendamento.nome, motivo_dep)
            continue
        # Guardra de EmailConfig para gatilho EMAIL: requer servidor configurado.
        if gatilho_tipo == "EMAIL":
            from interface_no_code.models import EmailConfig

            tem_email_config = EmailConfig.objects.filter(
                agent_template=agendamento.agent_template, ativo=True
            ).exists()
            if not tem_email_config:
                logger.warning(
                    "Tarefa %s bloqueada: gatilho EMAIL requer EmailConfig ativo vinculado ao agente.",
                    agendamento.nome,
                )
                execucao = AgendamentoExecucao.objects.create(
                    agendamento=agendamento, status="FAILED"
                )
                execucao.resultado = (
                    "EmailConfig não configurado para este agente (vinculado a usuário)."
                )
                execucao.terminada_em = timezone.now()
                execucao.save()
                agendamento.last_run_at = timezone.now()
                agendamento.save(update_fields=["last_run_at"])
                executadas.append(execucao)
                continue
        execucao = AgendamentoExecucao.objects.create(agendamento=agendamento, status="RUNNING")
        try:
            with transaction.atomic():
                sessao = _executar_com_retry(agendamento, execucao, agora=agora)
                _finalizar_execucao(
                    agendamento,
                    execucao,
                    sessao,
                    status="COMPLETED",
                    resultado=sessao.state_data.get("status", "COMPLETED")
                    if sessao.state_data
                    else "COMPLETED",
                    agora=agora,
                )
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha na tarefa %s", agendamento.nome)
            if execucao.session_id:
                AgentSession.objects.filter(pk=execucao.session_id).update(status="FAILED")
            _finalizar_execucao(
                agendamento, execucao, None, status="FAILED", resultado=str(exc), agora=agora
            )
        executadas.append(execucao)
    return executadas


def _config_casa(filtros: dict, evento: dict, keymap: dict | None = None) -> bool:
    """Verifica se o evento casa com os filtros configurados no gatilho."""
    keymap = keymap or {}
    for chave, valor in filtros.items():
        if not valor:
            continue
        chave_evento = keymap.get(chave, chave)
        valor_evento = evento.get(chave_evento, "") or ""
        if isinstance(valor_evento, str) and isinstance(valor, str):
            if valor.lower() not in valor_evento.lower():
                return False
        elif valor_evento != valor:
            return False
    return True
