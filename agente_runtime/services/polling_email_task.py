# TRACE: 008-alta-coesao-baixo-acoplamento | Task Celery de polling IMAP para disparar tarefas rotineiras por e-mail. | sha256:33ab8389
# TRACE: 008-alta-coesao-baixo-acoplamento | Task Celery de polling IMAP para gatilho EMAIL de tarefas | sha256:pendente
"""Task Celery de polling IMAP para disparar tarefas rotineiras por e-mail.

Esta task é executada periodicamente pelo Celery beat. Para cada
EmailConfig ativa, conecta ao servidor IMAP, lê e-mails não lidos,
aplica filtros de gatilho e dispara os agendamentos compatíveis.

Princípios de segurança:
- Conexão apenas via IMAPS (SSL/TLS).
- Rate limiting por provedor para evitar bloqueio.
- Idempotência por UID do IMAP.
- Marca \\Seen apenas após execução bem-sucedida.
- Isolamento por agente/departamento.
- Falha de um e-mail não trava o processamento dos demais.
"""

from __future__ import annotations

import logging

from celery import shared_task

from agente_runtime.services.polling_email import (
    RateLimitador,
    conectar_imap,
    deve_marcar_como_lido,
    deve_processar_email,
    email_casa_com_filtro,
    encontrar_agendamentos_para_email,
    marcar_uid_processado,
    uid_ja_processado,
)
from interface_no_code.models import EmailConfig

logger = logging.getLogger(__name__)

# Limite de conexões simultâneas por provedor por minuto
LIMITE_CONEXOES_POR_PROVEDOR = 5


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def task_polling_email(self) -> dict:
    """Task Celery: faz polling de e-mails em todas as EmailConfig ativas.

    Para cada configuração ativa:
    1. Conecta ao servidor IMAP via SSL.
    2. Seleciona caixa de entrada.
    3. Busca e-mails não lidos.
    4. Para cada e-mail, verifica se casa com filtros de algum agendamento.
    5. Se casar, dispara executar_agendamentos_por_gatilho.
    6. Marca como lido apenas se a execução foi bem-sucedida.
    7. Marca UID como processado para idempotência.

    Returns:
        Dicionário com estatísticas da execução.
    """
    estatisticas = {
        "configs_processadas": 0,
        "emails_lidos": 0,
        "emails_processados": 0,
        "agendamentos_disparados": 0,
        "erros": 0,
    }

    # Busca todas as configurações de email ativas
    configs_ativas = EmailConfig.objects.filter(ativo=True).select_related("user", "agent_template")

    rate_limitador = RateLimitador(limite_por_minuto=LIMITE_CONEXOES_POR_PROVEDOR)

    for config in configs_ativas:
        provedor = config.provedor

        # Rate limiting: não excede conexões por provedor
        if not rate_limitador.pode_conectar(provedor):
            logger.warning(
                "Polling email: rate limit atingido para provedor %s, pulando",
                provedor,
            )
            continue

        conexao = None
        try:
            # Rate limiting: registra a conexão
            rate_limitador.registrar_conexao(provedor)

            # Conecta ao servidor IMAP
            senha = config.obter_senha_imap()
            conexao = conectar_imap(
                host=config.imap_host,
                porta=config.imap_port,
                usuario=config.imap_usuario,
                senha=senha,
                timeout=30,
            )

            # Seleciona caixa de entrada
            conexao.select("INBOX")

            # Busca e-mails não lidos
            status, mensagens = conexao.search(None, "UNSEEN")
            if status != "OK":
                logger.warning(
                    "Polling email: falha ao buscar e-mails para %s",
                    config.imap_usuario,
                )
                continue

            ids_mensagens = mensagens[0].split() if mensagens[0] else []
            estatisticas["emails_lidos"] += len(ids_mensagens)

            # Determina o agente associado (se houver)
            agente_id = str(config.agent_template_id) if config.agent_template_id else None

            for msg_id in ids_mensagens:
                try:
                    # Busca o conteúdo do e-mail
                    status, dados = conexao.fetch(msg_id, "(RFC822)")
                    if status != "OK" or not dados:
                        continue

                    # Extrai cabeçalhos relevantes
                    mensagem_bytes = dados[0][1] if isinstance(dados[0], tuple) else b""
                    mensagem_texto = mensagem_bytes.decode("utf-8", errors="replace")

                    # Extrai from e subject de forma simples
                    from_val = ""
                    assunto_val = ""
                    for linha in mensagem_texto.split("\n"):
                        linha_lower = linha.lower()
                        if linha_lower.startswith("from:"):
                            from_val = linha.split(":", 1)[1].strip()
                        elif linha_lower.startswith("subject:"):
                            assunto_val = linha.split(":", 1)[1].strip()

                    evento = {
                        "from": from_val,
                        "subject": assunto_val,
                        "msg_id": msg_id.decode() if isinstance(msg_id, bytes) else str(msg_id),
                    }

                    # Verifica idempotência por UID
                    uid_imap = evento["msg_id"]
                    if uid_ja_processado(str(config.id), uid_imap):
                        continue

                    # Encontra agendamentos compatíveis
                    agendamentos = encontrar_agendamentos_para_email(evento, agente_id=agente_id)

                    if not agendamentos:
                        # Nenhum agendamento casa com este e-mail
                        continue

                    estatisticas["emails_processados"] += 1

                    # Marca UID como processado para idempotência
                    marcar_uid_processado(str(config.id), uid_imap)

                    # Dispara cada agendamento compatível
                    for agendamento in agendamentos:
                        from agente_runtime.agendamento import (
                            executar_agendamentos_por_gatilho,
                        )

                        resultado = executar_agendamentos_por_gatilho(
                            "EMAIL",
                            config=evento,
                            department_id=str(agendamento.agent_template.department_id),
                        )

                        estatisticas["agendamentos_disparados"] += len(resultado)

                        # Marca como lido apenas se pelo menos uma execução foi bem-sucedida
                        executou_com_sucesso = any(r.status == "COMPLETED" for r in resultado)
                        if executou_com_sucesso:
                            conexao.store(msg_id, "+FLAGS", "\\Seen")

                except Exception as exc:  # noqa: BLE001
                    logger.exception(
                        "Polling email: falha ao processar e-mail %s: %s",
                        msg_id,
                        exc,
                    )
                    estatisticas["erros"] += 1
                    continue

            estatisticas["configs_processadas"] += 1

        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "Polling email: falha ao processar config %s: %s",
                config.imap_usuario,
                exc,
            )
            estatisticas["erros"] += 1
            # Tenta fazer logout se a conexão estiver aberta
            if conexao is not None:
                try:
                    conexao.logout()
                except Exception:  # noqa: BLE001
                    pass
            continue

        finally:
            if conexao is not None:
                try:
                    conexao.logout()
                except Exception:  # noqa: BLE001
                    pass

    logger.info(
        "Polling email: concluído | configs=%d emails_lidos=%d emails_processados=%d "
        "agendamentos_disparados=%d erros=%d",
        estatisticas["configs_processadas"],
        estatisticas["emails_lidos"],
        estatisticas["emails_processados"],
        estatisticas["agendamentos_disparados"],
        estatisticas["erros"],
    )

    return estatisticas
