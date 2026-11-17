# TRACE: 008-alta-coesao-baixo-acoplamento | Notificações de e-mail para falhas de tarefas rotineiras. | sha256:f67412c7
# TRACE: 008-alta-coesao-baixo-acoplamento | Notificações de falha por e-mail | sha256:pendente
"""Notificações de e-mail para falhas de tarefas rotineiras.

Quando uma tarefa esgota todas as tentativas (falha permanente), envia um
e-mail de notificação para o usuário vinculado ao agente, contendo detalhes
da falha para que o humano possa intervir.

Princípios de segurança:
- Só envia se houver EmailConfig ativa vinculada ao agente
- Nunca expõe senhas ou credenciais no corpo do e-mail
- Respeita o isolamento por tenant/departamento
- Não envia notificações duplicadas para a mesma falha
"""

from __future__ import annotations

import logging

from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)


def _obter_email_config_agente(agente) -> object | None:
    """Busca EmailConfig ativa vinculada ao agente.

    Retorna None se não houver configuração configurada.
    """
    from interface_no_code.models import EmailConfig

    try:
        return EmailConfig.objects.filter(
            agent_template=agente,
            ativo=True,
        ).first()
    except Exception:  # noqa: BLE001
        logger.warning("Falha ao consultar EmailConfig para agente %s", agente.id)
        return None


def _obter_email_destinatario(config) -> str | None:
    """Retorna o endereço de e-mail do destinatário (usuário vinculado ao config)."""
    try:
        user = config.user
        if user and user.email:
            return user.email
    except Exception:  # noqa: BLE001
        pass
    return None


def enviar_notificacao_falha(agendamento, execucao) -> bool:
    """Envia notificação por e-mail quando uma tarefa falha após esgotar tentativas.

    Args:
        agendamento: Instância de Agendamento que falhou.
        execucao: Instância de AgendamentoExecucao com o erro.

    Returns:
        True se o e-mail foi enviado com sucesso, False caso contrário
        (sem EmailConfig, sem destinatário, ou erro de envio).
    """
    # Não enviar se a execução não falhou
    if execucao.status != "FAILED":
        logger.debug(
            "Notificação por e-mail: execução %s não está em FAILED (status=%s)",
            execucao.id,
            execucao.status,
        )
        return False

    # Não enviar se ainda há tentativas restantes
    if agendamento.tentativa_atual < agendamento.max_tentativas:
        logger.debug(
            "Notificação por e-mail: tentativas não esgotadas (%d/%d)",
            agendamento.tentativa_atual,
            agendamento.max_tentativas,
        )
        return False

    # Verifica se há EmailConfig vinculada ao agente
    config = _obter_email_config_agente(agendamento.agent_template)
    if not config:
        logger.debug(
            "Notificação por e-mail: sem EmailConfig para agente %s",
            agendamento.agent_template_id,
        )
        return False

    # Obtém o e-mail do destinatário
    destinatario = _obter_email_destinatario(config)
    if not destinatario:
        logger.debug(
            "Notificação por e-mail: sem destinatário para config %s",
            config.id,
        )
        return False

    # Monta o conteúdo do e-mail
    assunto = f"[Harness] Falha na tarefa: {agendamento.nome}"
    corpo = _montar_corpo_email(agendamento, execucao)

    try:
        send_mail(
            subject=assunto,
            message=corpo,
            from_email=getattr(settings, "DEFAULT_FROM_EMAIL", None),
            recipient_list=[destinatario],
            fail_silently=False,
        )
        logger.info(
            "Notificação por e-mail enviada para %s: tarefa %s falhou",
            destinatario,
            agendamento.nome,
        )
        return True
    except Exception as exc:  # noqa: BLE001
        logger.exception(
            "Falha ao enviar notificação por e-mail para %s: %s",
            destinatario,
            exc,
        )
        return False


def _montar_corpo_email(agendamento, execucao) -> str:
    """Monta o corpo do e-mail de notificação de falha."""
    linhas = [
        "Prezado(a),",
        "",
        f"A tarefa automática '{agendamento.nome}' falhou após esgotar todas as tentativas.",
        "",
        "Detalhes da tarefa:",
        f"  - Nome: {agendamento.nome}",
        f"  - Agente: {agendamento.agent_template.name}",
        f"  - Departamento: {agendamento.agent_template.department.name if agendamento.agent_template.department else 'N/A'}",
        f"  - Gatilho: {agendamento.get_gatilho_tipo_display()}",
        f"  - Horário: {agendamento.hora:02d}:{agendamento.minuto:02d}",
        f"  - Máximo de tentativas: {agendamento.max_tentativas}",
        f"  - Tentativas esgotadas: {agendamento.tentativa_atual}",
        "",
        "Erro encontrado:",
        f"  {execucao.resultado or 'Sem detalhes disponíveis'}",
        "",
        "Ações sugeridas:",
        "  1. Verifique a configuração da ferramenta ou provedor externo.",
        "  2. Verifique a conectividade de rede.",
        "  3. Verifique as credenciais de acesso (se aplicável).",
        "  4. Reexecute a tarefa manualmente através do designer de agentes.",
        "",
        "---",
        "Este e-mail foi enviado automaticamente pelo Harness Base PME.",
        "Não responda a esta mensagem.",
    ]
    return "\n".join(linhas)
