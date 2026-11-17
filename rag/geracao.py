# TRACE: 008-alta-coesao-baixo-acoplamento | Geração: augmentation (vetor + grafo → prompt) e resposta via roteador. | sha256:a92c10c5
"""Geração: augmentation (vetor + grafo → prompt) e resposta via roteador."""

import logging

from rag.llm import chamar_llm
from rag.services.grafo_epochdb import consultar_entidades, consultar_relacoes

logger = logging.getLogger(__name__)

PROMPT_SISTEMA = (
    "Você é o assistente de conhecimento de uma empresa (PME). Responda em "
    "português com base SOMENTE no contexto fornecido. Sempre que usar uma "
    "informação, cite a origem no formato [fonte: NOME_DO_DOCUMENTO, p. PÁGINA]. "
    "Se o documento não tiver página, use [fonte: NOME_DO_DOCUMENTO]. "
    "Se o contexto não contiver a resposta, diga que não encontrou no material indexado. "
    "Não invente citações nem documentos que não estejam no contexto."
)


def montar_contexto(
    *,
    chunks: list[dict],
    entidades: list[dict],
    relacoes: list[dict],
    max_chars: int = 6000,
) -> str:
    """Monta o contexto final em texto/markdown combinando vetor + grafo."""
    blocos = ["## Trechos do documento", ""]
    chars = 0
    for chunk in chunks:
        fonte = chunk.get("source") or "sem referência"
        trecho = f"- (fonte: {fonte}) {chunk.get('texto', '')}"
        if chars + len(trecho) > max_chars:
            break
        blocos.append(trecho)
        chars += len(trecho)

    if entidades or relacoes:
        blocos += ["", "## Conhecimento relacional (grafo)", ""]
        for ent in entidades:
            tipos = ", ".join(ent.get("tipos", [])) or "DESCONHECIDO"
            blocos.append(f"- Entidade: {ent.get('nome')} [{tipos}] — {ent.get('descricao', '')}")
        for rel in relacoes:
            blocos.append(
                f"- {rel.get('origem')} -[{rel.get('tipo')}]-> {rel.get('destino')} "
                f"(força {rel.get('strength', 0)})"
            )

    return "\n".join(blocos)


def gerar_resposta(
    *,
    tenant_id: str,
    consulta: str,
    contexto: str,
    max_tokens: int = 1024,
) -> dict:
    """Gera a resposta final via roteador de provedores do Harness.

    Returns:
        Dict com ``resposta`` e ``tokens``.
    """
    mensagem = f"Contexto:\n{contexto}\n\nPergunta: {consulta}"
    resposta = chamar_llm(
        tenant_id,
        PROMPT_SISTEMA,
        mensagem,
        max_tokens=max_tokens,
    )
    return {"resposta": resposta}
