# TRACE: 008-alta-coesao-baixo-acoplamento | Gestão de memória de curto prazo para sessões de agente. | sha256:ec51c5af
# TRACE: 008-alta-coesao-baixo-acoplamento | Memória de curto prazo com compactação automática | sha256:pendente
"""Gestão de memória de curto prazo para sessões de agente.

Permite que tarefas longas e complexas não esgotem a janela de contexto
do LLM. Quando o contexto acumulado excede um limite de tokens, as
mensagens antigas são resumidas em uma única mensagem de sistema e as
últimas N mensagens são mantidas intactas.

O resumo por sessão é persistido no cache do Django (compartilhado entre
workers Celery) com TTL, permitindo que a compactação seja consistente
mesmo em ambiente multiprocesso.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from django.core.cache import cache

logger = logging.getLogger(__name__)

# Estimativa conservadora: ~4 caracteres por token (sem tiktoken instalado).
CHARS_POR_TOKEN = 4

# TTL do resumo de sessão no cache: 24 horas.
RESUMO_TTL_S = 24 * 60 * 60


def estimar_tokens(texto: str) -> int:
    """Estima a quantidade de tokens em um texto.

    Usa heurística de ~4 caracteres por token quando ``tiktoken`` não está
    disponível. É uma estimativa conservadora (superestima ligeiramente),
    o que é seguro para fins de corte de contexto.
    """
    if not texto:
        return 0
    try:
        import tiktoken  # type: ignore

        enc = tiktoken.get_encoding("cl100k_base")
        return len(enc.encode(texto))
    except ImportError:
        return max(1, len(texto) // CHARS_POR_TOKEN)


def estimar_tokens_mensagens(mensagens: list[dict]) -> int:
    """Estima o total de tokens de uma lista de mensagens."""
    total = 0
    for msg in mensagens:
        role = msg.get("role", "")
        content = msg.get("content", "") or ""
        # Cada mensagem tem overhead de role + content + formatação.
        total += len(role) + len(content) + 4
    return total


def estourou_limite_contexto(mensagens: list[dict], limite_tokens: int) -> bool:
    """Verifica se o contexto excede o limite de tokens.

    Args:
        mensagens: Lista de mensagens com ``role`` e ``content``.
        limite_tokens: Limite máximo de tokens permitido.

    Returns:
        ``True`` se o contexto excede o limite.
    """
    return estimar_tokens_mensagens(mensagens) > limite_tokens


def _resumir_mensagens(mensagens: list[dict]) -> str:
    """Gera um resumo extrativo de uma lista de mensagens.

    Extrai as mensagens de usuário (perguntas/tarefas) e as respostas
    principais do assistente, criando um resumo conciso que preserva
    o objetivo e os resultados já obtidos.

    Args:
        mensagens: Lista de mensagens antigas para resumir.

    Returns:
        Texto de resumo em português.
    """
    perguntas = [m.get("content", "") for m in mensagens if m.get("role") == "user"]
    respostas = [m.get("content", "") for m in mensagens if m.get("role") == "assistant"]

    partes: list[str] = []
    if perguntas:
        partes.append("Perguntas/tarefas anteriores:")
        for p in perguntas[:5]:
            partes.append(f"- {p[:120]}")
    if respostas:
        partes.append("Resultados obtidos:")
        for r in respostas[:5]:
            partes.append(f"- {r[:120]}")

    if not partes:
        return "Contexto anterior: sem conteudo relevante."

    return "\n".join(partes)


def compactar_contexto(
    mensagens: list[dict],
    manter_ultimas: int = 5,
    limite_tokens: int = 4000,
) -> list[dict]:
    """Compacta o contexto resumindo mensagens antigas.

    Mantém as ``manter_ultimas`` mensagens mais recentes intactas e
    substitui as anteriores por uma única mensagem de sistema com o
    resumo do que foi discutido.

    Args:
        mensagens: Lista de mensagens (ordem cronológica).
        manter_ultimas: Quantas mensagens finais manter intactas.
        limite_tokens: Limite de tokens para acionar compactacao.

    Returns:
        Lista de mensagens compactada.
    """
    if not mensagens:
        return []

    if not estourou_limite_contexto(mensagens, limite_tokens):
        return mensagens

    if manter_ultimas <= 0:
        manter_ultimas = 1

    # Separa as últimas mensagens (intactas) das antigas (para resumir).
    num_antigas = len(mensagens) - manter_ultimas
    if num_antigas <= 0:
        return mensagens

    antigas = mensagens[:num_antigas]
    recentes = mensagens[num_antigas:]

    resumo = _resumir_mensagens(antigas)

    mensagem_resumo = {
        "role": "system",
        "content": (
            "## Resumo do contexto anterior (compactado)\n" + resumo + "\n\n--- Fim do resumo ---\n"
        ),
    }

    return [mensagem_resumo] + recentes


class MemoriaSessao:
    """Gerencia o resumo de memória de curto prazo de uma sessão.

    Usa o cache do Django para persistir o resumo entre turnos e entre
    workers, garantindo consistencia em ambiente multiprocesso.
    """

    def __init__(self, sessao_id: str):
        self.sessao_id = sessao_id
        self.chave = f"memoria_sessao:{sessao_id}"

    def obter_resumo(self) -> str | None:
        """Retorna o resumo armazenado, se houver."""
        return cache.get(self.chave)

    def adicionar_resumo(self, resumo: str, ttl: int = RESUMO_TTL_S) -> None:
        """Armazena o resumo da sessão no cache."""
        cache.set(self.chave, resumo, timeout=ttl)

    def limpar(self) -> None:
        """Remove o resumo da sessão do cache."""
        cache.delete(self.chave)
