# TRACE: 008-alta-coesao-baixo-acoplamento | Bridge A2A — delegacao de tarefas entre agentes via a2a-sdk. | sha256:7767e699
# TRACE: 008-alta-coesao-baixo-acoplamento | Bridge A2A — delegacao de tarefas entre agentes via a2a-sdk. | sha256:placeholder
"""Bridge A2A — delegacao de tarefas entre agentes via a2a-sdk.

Inclui:
- Circuit breaker para agentes remotos instáveis
- Retry com backoff exponencial para falhas transitórias
- Timeout configurável por agente
- Propagação de trace context (observabilidade distribuída)
- Descoberta automática de Agent Cards via .well-known
"""

import logging
import time

import httpx

from a2a_hub.services.descoberta import (
    CircuitBreakerA2A,
    calcular_checksum_card,
    headers_com_trace,
)
from billing_byok.services.vault import VaultRefInvalida
from permissoes.filtro_saida import validar_egress

logger = logging.getLogger(__name__)

# Instância de circuit breaker compartilhada (por agente card, em produção
# idealmente seria um dicionário keyado por card.id)
_circuit_breakers: dict[str, CircuitBreakerA2A] = {}


def _obter_circuit_breaker(card_id: str) -> CircuitBreakerA2A:
    if card_id not in _circuit_breakers:
        _circuit_breakers[card_id] = CircuitBreakerA2A()
    return _circuit_breakers[card_id]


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

_ERROS_TRANSITORIOS = frozenset(
    {
        "timeout",
        "timed out",
        "connection error",
        "connect timeout",
        "read timeout",
        "503",
        "502",
        "429",
    }
)


def _eh_erro_transitorio(erro_str: str) -> bool:
    """Verifica se o erro é transitório (merece retry)."""
    return any(tok in erro_str.lower() for tok in _ERROS_TRANSITORIOS)


def _delegar_tarefa(
    card,
    mensagem_texto: str,
    employee=None,
    timeout_s: int | None = None,
    max_retries: int | None = None,
) -> dict:
    """Executa a delegação (corpo interno); ``delegar_tarefa`` audita o retorno.

    Args:
        card: A2aAgentCard instance
        mensagem_texto: Texto da mensagem a enviar
        employee: Employee que está delegando (opcional, para audit log)
        timeout_s: Timeout em segundos (usa o do card se não informado)
        max_retries: Máximo de tentativas (usa o do card se não informado)

    Returns:
        dict com 'resultado' ou 'erro'
    """
    card_id = str(card.id)
    cb = _obter_circuit_breaker(card_id)

    # Verifica circuit breaker
    if not cb.pode_executar():
        return {
            "erro": "circuit_breaker_aberto",
            "duracao_ms": 0,
            "circuit_breaker": cb.state,
        }

    # Guardrail da Política de IA (fail-closed): sem política ativa com A2A
    # habilitado, nenhuma delegação sai do tenant. Import local evita ciclo
    # de carregamento (grafo → langgraph) no módulo do bridge.
    from agente_runtime.grafo.politica_guardrails import (
        carregar_politica_tenant,
        verificar_a2a,
    )

    estado_politica = {"politica_ia": carregar_politica_tenant(card.tenant_id)}
    endpoint = (card.endpoint_url or card.card_url or "").rstrip("/")
    ok_politica, motivo_politica = verificar_a2a(
        estado_politica, endpoint, auth_type=card.auth_type or "none"
    )
    if not ok_politica:
        logger.warning(
            "[a2a] delegação bloqueada pela política | tenant=%s card=%s motivo=%s",
            card.tenant_id,
            card.nome,
            motivo_politica,
        )
        return {
            "erro": f"bloqueado_por_politica: {motivo_politica}",
            "duracao_ms": 0,
            "politica_ia": True,
        }

    # Usa configurações do card se não fornecidas
    if timeout_s is None:
        timeout_s = int(card.timeout_s or 30)
    if max_retries is None:
        max_retries = int(card.max_retries or 2)

    tenant_id = str(card.tenant_id) if card.tenant else "unknown"
    inicio = time.monotonic()

    ultima_excecao = None

    for tentativa in range(max_retries + 1):
        try:
            endpoint = card.endpoint_url.rstrip("/")
            # A2A roda na topologia do PME (LAN/loopback legitimos); metadata e
            # link-local continuam bloqueados pelo filtro (T134).
            validar_egress(endpoint, permitir_rede_local=True)
            auth_headers = _auth_headers(card)
            trace_headers = headers_com_trace()
            todos_headers = {**auth_headers, **trace_headers}

            with httpx.Client(timeout=timeout_s) as client:
                resp = client.post(
                    endpoint,
                    json={
                        "jsonrpc": "2.0",
                        "id": str(tentativa + 1),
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
                    headers=todos_headers,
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
                    # Erro JSON-RPC não é transitório, não faz retry
                    cb.registrar_falha()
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

                cb.registrar_sucesso()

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
                # HTTP 5xx ou 429 podem ser transitórios
                if resp.status_code in (502, 503, 504, 429) and tentativa < max_retries:
                    ultima_excecao = Exception(erro_msg)
                    delay = 2**tentativa
                    logger.warning(
                        "[a2a] retry %d/%d em %ds | %s",
                        tentativa + 1,
                        max_retries,
                        delay,
                        erro_msg,
                    )
                    time.sleep(delay)
                    continue
                return {"erro": erro_msg, "duracao_ms": duracao_ms}

        except (httpx.TimeoutException, httpx.ConnectError, httpx.ReadTimeout) as exc:
            duracao_ms = int((time.monotonic() - inicio) * 1000)
            ultima_excecao = exc
            logger.warning(
                "[a2a] delegar_tarefa timeout/connect | tenant=%s card=%s tentativa=%d/%d erro=%s",
                tenant_id,
                card.nome,
                tentativa + 1,
                max_retries + 1,
                exc,
            )
            if tentativa < max_retries:
                delay = 2**tentativa
                time.sleep(delay)
                continue
            cb.registrar_falha()
            return {"erro": str(exc), "duracao_ms": duracao_ms}

        except Exception as exc:
            duracao_ms = int((time.monotonic() - inicio) * 1000)
            ultima_excecao = exc
            logger.warning(
                "[a2a] delegar_tarefa FALHA | tenant=%s card=%s duracao=%sms erro=%s",
                tenant_id,
                card.nome,
                duracao_ms,
                exc,
            )
            cb.registrar_falha()
            return {"erro": str(exc), "duracao_ms": duracao_ms}

    # Se chegou aqui, todas as tentativas falharam
    cb.registrar_falha()
    return {
        "erro": str(ultima_excecao) if ultima_excecao else "todas as tentativas falharam",
        "duracao_ms": int((time.monotonic() - inicio) * 1000),
    }


def _registrar_log(card, employee, mensagem_texto: str, resultado: dict) -> None:
    """Grava ``A2aDelegationLog`` para uma delegação (RN-03/RF-07).

    Best-effort: auditoria nunca derruba a delegação. Cards não persistidos
    (sem PK) são ignorados.

    Args:
        card: Agent Card de destino.
        employee: Employee que delegou (opcional).
        mensagem_texto: Mensagem enviada.
        resultado: Retorno de :func:`_delegar_tarefa`.
    """
    if getattr(card, "pk", None) is None:
        return

    erro = str(resultado.get("erro") or "")
    interno = resultado.get("resultado") or {}
    if erro:
        transitório = "timeout" in erro.lower() or "timed out" in erro.lower()
        status = "timeout" if transitório else "failed"
        resumo = erro
    else:
        status = "ok"
        resumo = str(interno.get("content") or "")

    try:
        from a2a_hub.models import A2aDelegationLog

        A2aDelegationLog.objects.create(
            employee=employee if getattr(employee, "pk", None) else None,
            agent_card=card,
            operacao="SendMessage",
            message_text=(mensagem_texto or "")[:2000],
            result_summary=resumo[:500],
            status=status,
            duration_ms=int(resultado.get("duracao_ms") or 0),
            task_id_a2a=str(interno.get("task_id") or "")[:100],
        )
    except Exception:  # noqa: BLE001
        logger.warning("[a2a] falha ao registrar A2aDelegationLog", exc_info=True)


def delegar_tarefa(
    card,
    mensagem_texto: str,
    employee=None,
    timeout_s: int | None = None,
    max_retries: int | None = None,
) -> dict:
    """Delega uma tarefa para um agente A2A via SendMessage e audita o resultado.

    Ponto único de saída usado pelo runtime (tool ``a2a_delegar``): executa
    :func:`_delegar_tarefa` e registra ``A2aDelegationLog`` em qualquer
    desfecho (sucesso, falha, timeout ou bloqueio da Política de IA).

    Args:
        card: A2aAgentCard instance
        mensagem_texto: Texto da mensagem a enviar
        employee: Employee que está delegando (opcional, para audit log)
        timeout_s: Timeout em segundos (usa o do card se não informado)
        max_retries: Máximo de tentativas (usa o do card se não informado)

    Returns:
        dict com 'resultado' ou 'erro'
    """
    resultado = _delegar_tarefa(
        card,
        mensagem_texto,
        employee=employee,
        timeout_s=timeout_s,
        max_retries=max_retries,
    )
    _registrar_log(card, employee, mensagem_texto, resultado)
    return resultado


def descobrir_e_importar_card(url_base: str) -> dict | None:
    """Descobre um Agent Card remoto e retorna seus dados normalizados.

    Útil para integração automática sem cadastro manual.

    Args:
        url_base: URL base do agente remoto.

    Returns:
        Dict com dados do Agent Card ou None.
    """
    from a2a_hub.services.descoberta import descobridor_agent_card

    descoberto = descobridor_agent_card.descobrir(url_base)
    if descoberto is None:
        return None
    return {
        "nome": descoberto.dados.get("name", "Agente Desconhecido"),
        "descricao": descoberto.dados.get("description", ""),
        "card_url": descoberto.card_url,
        "endpoint_url": descoberto.url_base,
        "version": descoberto.dados.get("version", "1.0"),
        "provider_org": descoberto.dados.get("provider", {}).get("organization", "")
        if isinstance(descoberto.dados.get("provider"), dict)
        else "",
        "capabilities": descoberto.dados.get("capabilities", {}),
        "skills": descoberto.dados.get("skills", []),
        "checksum": calcular_checksum_card(descoberto.dados),
    }


__all__ = [
    "delegar_tarefa",
    "descobrir_e_importar_card",
    "_auth_headers",
    "_extrair_conteudo_a2a",
    "_circuit_breakers",
    "_obter_circuit_breaker",
]
