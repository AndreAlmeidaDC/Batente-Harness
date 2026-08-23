"""Bridge A2A — delegacao de tarefas entre agentes via a2a-sdk."""

import logging
import time

logger = logging.getLogger(__name__)


def delegar_tarefa(card, mensagem_texto, employee=None):
    """Delega uma tarefa para um agente A2A via SendMessage.

    Args:
        card: A2aAgentCard instance
        mensagem_texto: Texto da mensagem a enviar
        employee: Employee que está delegando (opcional, para audit log)

    Returns:
        dict com 'resultado' ou 'erro'
    """
    inicio = time.monotonic()
    tenant_id = str(card.tenant_id) if card.tenant else "unknown"

    logger.info(
        "[a2a] delegar_tarefa inicio | tenant=%s card=%s",
        tenant_id,
        card.nome,
    )

    try:
        import httpx
        from a2a.types import (
            Message,
            SendMessageRequest,
            TextPart,
        )

        endpoint = card.endpoint_url.rstrip("/")
        auth_headers = {}

        if card.auth_type == "api_key" and card.auth_config:
            header_name = card.auth_config.get("header", "X-API-Key")
            auth_headers[header_name] = card.auth_config.get("key", "")

        elif card.auth_type == "bearer" and card.auth_config:
            auth_headers["Authorization"] = (
                f"Bearer {card.auth_config.get('key', '')}"
            )

        request = SendMessageRequest(
            message=Message(
                role="user",
                parts=[TextPart(text=mensagem_texto)],
            ),
        )

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                endpoint,
                json={
                    "jsonrpc": "2.0",
                    "id": "1",
                    "method": "SendMessage",
                    "params": {
                        "message": {
                            "role": "ROLE_USER",
                            "parts": [{"text": mensagem_texto}],
                        },
                        "configuration": {
                            "return_immediately": True,
                        },
                    },
                },
                headers=auth_headers,
            )

            duracao_ms = int((time.monotonic() - inicio) * 1000)

            if resp.status_code == 200:
                data = resp.json()
                result = data.get("result", {})
                task = result.get("task", {})
                task_id = task.get("id", "")
                status = task.get("status", {}).get("state", "UNKNOWN")

                logger.info(
                    "[a2a] delegar_tarefa OK | tenant=%s card=%s duracao=%sms task=%s status=%s",
                    tenant_id,
                    card.nome,
                    duracao_ms,
                    task_id,
                    status,
                )

                return {
                    "resultado": {
                        "task_id": task_id,
                        "status": status,
                        "duracao_ms": duracao_ms,
                    },
                    "duracao_ms": duracao_ms,
                }
            else:
                erro_msg = f"HTTP {resp.status_code}: {resp.text[:200]}"
                logger.warning(
                    "[a2a] delegar_tarefa FALHA | tenant=%s card=%s duracao=%sms erro=%s",
                    tenant_id,
                    card.nome,
                    duracao_ms,
                    erro_msg,
                )
                return {"erro": erro_msg, "duracao_ms": duracao_ms}

    except Exception as exc:
        duracao_ms = int((time.monotonic() - inicio) * 1000)
        logger.warning(
            "[a2a] delegar_tarefa FALHA | tenant=%s card=%s duracao=%sms erro=%s",
            tenant_id,
            card.nome,
            duracao_ms,
            exc,
        )
        return {"erro": str(exc), "duracao_ms": duracao_ms}
