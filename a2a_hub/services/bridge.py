"""Bridge A2A — delegacao de tarefas entre agentes via a2a-sdk."""

import logging
import time

from billing_byok.services.vault import VaultRefInvalida
from permissoes.filtro_saida import validar_egress

logger = logging.getLogger(__name__)


def _auth_headers(card) -> dict:
    """Monta headers de autenticacao do card a partir do Vault (T137).

    O segredo vive apenas no Vault (`auth_config["vault_ref"]`); o caminho
    plaintext (`auth_config["key"]`) foi removido. Ref ausente ou invalida
    resulta em header vazio (fail-closed — a chamada vai receber 401/403
    do destino em vez de trafegar credencial errada ou nula).

    Args:
        card: A2aAgentCard com `auth_type`, `auth_config.header` e `vault_ref`.

    Returns:
        Dict de headers HTTP (vazio quando não há segredo utilizável).
    """
    if card.auth_type not in ("api_key", "bearer") or not card.auth_config:
        return {}
    ref = card.auth_config.get("vault_ref")
    if not ref:
        return {}

    from mcp_hub.services.credentials import credential_service

    try:
        segredo = credential_service.obter_credencial(ref)
    except (VaultRefInvalida, OSError):
        logger.warning("[a2a] vault ref invalida | card=%s | ref=%s", card.id, ref)
        return {}
    if not segredo:
        return {}
    if card.auth_type == "api_key":
        return {card.auth_config.get("header", "X-API-Key"): segredo}
    return {"Authorization": f"Bearer {segredo}"}


def _textos_das_partes(partes) -> list[str]:
    """Extrai os campos ``text`` de uma lista de parts A2A (T150)."""
    if not isinstance(partes, list):
        return []
    return [p["text"] for p in partes if isinstance(p, dict) and p.get("text")]


def _extrair_conteudo_a2a(task: dict) -> str:
    """Texto de resposta da task A2A — `status.message` + `artifacts` (T150).

    Sem isto a delegação devolvia só `task_id`/`status`: o conteúdo real
    da resposta do agente remoto se perdia no contrato de retorno.

    Args:
        task: Dict ``task`` do resultado do SendMessage.

    Returns:
        Texto concatenado (vazio quando a task não trouxe resposta).
    """
    if not isinstance(task, dict):
        return ""
    pedacos: list[str] = []
    status = task.get("status") or {}
    if isinstance(status, dict):
        mensagem = status.get("message") or {}
        if isinstance(mensagem, dict):
            pedacos.extend(_textos_das_partes(mensagem.get("parts")))
    for artefato in task.get("artifacts") or []:
        if isinstance(artefato, dict):
            pedacos.extend(_textos_das_partes(artefato.get("parts")))
    return "\n".join(p for p in pedacos if p)


_ESTADOS_FALHA = frozenset({"failed", "canceled", "task_state_failed", "task_state_canceled"})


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

        endpoint = card.endpoint_url.rstrip("/")
        # A2A roda na topologia do PME (LAN/loopback legitimos); metadata e
        # link-local continuam bloqueados pelo filtro (T134).
        validar_egress(endpoint, permitir_rede_local=True)
        auth_headers = _auth_headers(card)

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
                if data.get("error"):
                    erro_rpc = data["error"]
                    detalhe = (
                        erro_rpc.get("message", str(erro_rpc))
                        if isinstance(erro_rpc, dict)
                        else str(erro_rpc)
                    )
                    logger.warning(
                        "[a2a] delegar_tarefa JSONRPC | tenant=%s card=%s duracao=%sms erro=%s",
                        tenant_id,
                        card.nome,
                        duracao_ms,
                        detalhe,
                    )
                    return {"erro": f"JSON-RPC: {detalhe}", "duracao_ms": duracao_ms}
                result = data.get("result") or {}
                task = result.get("task") or {}
                task_id = task.get("id", "")
                status = (task.get("status") or {}).get("state") or "UNKNOWN"
                conteudo = _extrair_conteudo_a2a(task)

                logger.info(
                    "[a2a] delegar_tarefa OK | tenant=%s card=%s duracao=%sms task=%s status=%s",
                    tenant_id,
                    card.nome,
                    duracao_ms,
                    task_id,
                    status,
                )

                # T150: contrato não perde o `content` da resposta remota.
                resultado_interno = {
                    "task_id": task_id,
                    "status": status,
                    "content": conteudo,
                    "duracao_ms": duracao_ms,
                }
                if str(status).lower() in _ESTADOS_FALHA:
                    return {
                        "erro": f"task remota {status}",
                        "resultado": resultado_interno,
                        "duracao_ms": duracao_ms,
                    }
                return {
                    "resultado": resultado_interno,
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
