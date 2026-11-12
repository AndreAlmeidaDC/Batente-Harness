# TRACE: 008-alta-coesao-baixo-acoplamento | Tarefas rotineiras do agente (gatilhos e temporizador). | sha256:0334e96d
"""Tarefas rotineiras do agente (gatilhos e temporizador).

Dispara sessões de sistema (sem humano) dos agentes por:

- ``CRON``: temporizador com dias da semana + horário;
- ``EMAIL``: quando chega um novo e-mail (filtros opcionais);
- ``WEBHOOK``: chamada HTTP para o endpoint de disparo;
- ``MANUAL``: apenas quando o usuário clica em "Executar agora".
"""

import logging
import re
from datetime import timedelta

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


def criar_sessao_sistema(agent_template, mensagem: str) -> AgentSession:
    """Cria uma sessão de sistema (sem humano) para o agente."""
    return AgentSession.objects.create(
        agent_template=agent_template,
        employee=None,
        status="RUNNING",
        max_turns=agent_template.gates_config.get("max_turns", 15)
        if isinstance(agent_template.gates_config, dict)
        else 15,
    )


def _rodar(agendamento, execucao):
    """Cria a sessão e executa o blueprint do agente na rotina."""
    from agente_runtime.grafo.registry import registry

    sessao = criar_sessao_sistema(
        agendamento.agent_template, agendamento.prompt or agendamento.nome
    )
    execucao.session = sessao
    execucao.save(update_fields=["session"])
    runtime = registry.construir(agendamento.agent_template)
    runtime.rodar(sessao, agendamento.prompt or agendamento.nome)
    execucao.status = "COMPLETED"
    execucao.resultado = (
        sessao.state_data.get("status", "COMPLETED") if sessao.state_data else "COMPLETED"
    )
    return sessao


def executar_agendamentos_devidos(*, agora=None) -> list[AgendamentoExecucao]:
    """Executa os temporizadores ativos cuja próxima execução chegou.

    Para cada agendamento devido, cria uma sessão de sistema, roda o
    blueprint do agente e registra o histórico. Retorna as execuções.
    """
    agora = agora or timezone.now()
    devidos = Agendamento.objects.filter(is_active=True, gatilho_tipo="CRON")
    executadas = []
    for agendamento in devidos:
        if not agendamento_casa(agendamento, agora):
            continue
        execucao = AgendamentoExecucao.objects.create(agendamento=agendamento, status="RUNNING")
        sessao = None
        try:
            sessao = _rodar(agendamento, execucao)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha na tarefa %s", agendamento.nome)
            execucao.status = "FAILED"
            execucao.resultado = str(exc)
            if sessao:
                sessao.status = "FAILED"
                sessao.save(update_fields=["status"])
        finally:
            execucao.terminada_em = timezone.now()
            agendamento.last_run_at = agora
            agendamento.next_run_at = calcular_proxima_execucao(agendamento, desde=agora)
            agendamento.save(update_fields=["last_run_at", "next_run_at"])
            execucao.save()
            executadas.append(execucao)
    return executadas


_MAPEAMENTO_CAMPOS = {
    "EMAIL": {"remetente_contem": "from", "assunto_contem": "subject"},
}


def executar_agendamentos_por_gatilho(
    gatilho_tipo: str, *, config=None
) -> list[AgendamentoExecucao]:
    """Executa as tarefas disparadas por um evento (e-mail, webhook).

    ``config`` traz os dados do evento (ex.: ``{"from": "...", "subject": "..."}``
    para e-mail). Tarefas ativas com o mesmo tipo de gatilho e cuja
    configuração casa com o evento são executadas.
    """
    keymap = _MAPEAMENTO_CAMPOS.get(gatilho_tipo, {})
    agendamentos = Agendamento.objects.filter(is_active=True, gatilho_tipo=gatilho_tipo)
    executadas = []
    for agendamento in agendamentos:
        if not _config_casa(agendamento.gatilho_config or {}, config or {}, keymap):
            continue
        execucao = AgendamentoExecucao.objects.create(agendamento=agendamento, status="RUNNING")
        sessao = None
        try:
            sessao = _rodar(agendamento, execucao)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Falha na tarefa %s", agendamento.nome)
            execucao.status = "FAILED"
            execucao.resultado = str(exc)
            if sessao:
                sessao.status = "FAILED"
                sessao.save(update_fields=["status"])
        finally:
            execucao.terminada_em = timezone.now()
            agendamento.last_run_at = timezone.now()
            agendamento.save(update_fields=["last_run_at"])
            execucao.save()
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
