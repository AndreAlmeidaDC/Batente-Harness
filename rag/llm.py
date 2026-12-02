# TRACE: 008-alta-coesao-baixo-acoplamento | Acesso ao LLM exclusivamente via roteador de provedores do Harness. | sha256:80f051c2
"""Acesso ao LLM exclusivamente via roteador de provedores do Harness.

Nenhuma chamada direta a OpenAI/Anthropic/gemini é permitida neste app;
todas passam por `billing_byok.services.roteador.RoteadorLLM`, que
resolve o provedor por tenant e injeta a chave via Vault.
"""

import json
import logging

from billing_byok.services.roteador import RoteadorLLM, RoteamentoError

logger = logging.getLogger(__name__)

_roteador = RoteadorLLM()


def chamar_llm(
    tenant_id,
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 2048,
    temperatura: float = 0.0,
) -> str:
    """Executa uma chamada de chat via roteador e devolve o texto.

    Args:
        tenant_id: UUID do tenant (escopo do roteamento).
        system_prompt: instruções do sistema.
        user_prompt: entrada do usuário.
        max_tokens: limite de geração.
        temperatura: temperatura (0 = determinístico).

    Returns:
        Texto da resposta.
    """
    mensagens = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if temperatura == 0.0:
        mensagens[0]["content"] = f"{system_prompt}\n\n(Seja determinístico e objetivo.)"

    resposta = _roteador.chamar(tenant_id, mensagens, max_tokens=max_tokens)
    return resposta["content"].strip()


def chamar_llm_json(
    tenant_id,
    system_prompt: str,
    user_prompt: str,
    *,
    max_tokens: int = 4096,
) -> dict:
    """Chama o LLM e interpreta a resposta como JSON.

    Raises:
        RoteamentoError: se a resposta não puder ser interpretada.
    """
    texto = chamar_llm(
        tenant_id,
        f"{system_prompt}\n\nResponda estritamente em JSON válido, sem texto extra.",
        user_prompt,
        max_tokens=max_tokens,
    )
    try:
        inicio = texto.find("{")
        fim = texto.rfind("}")
        return json.loads(texto[inicio : fim + 1])
    except (ValueError, json.JSONDecodeError) as exc:
        raise RoteamentoError(f"Resposta do LLM não é JSON válido: {texto[:200]}") from exc
