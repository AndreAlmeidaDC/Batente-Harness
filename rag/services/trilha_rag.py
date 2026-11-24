# TRACE: 008-alta-coesao-baixo-acoplamento | Registro de trilha de rastreamento de consultas RAG para auditoria. | sha256:b96cffcf
"""Registro de trilha de rastreamento de consultas RAG para auditoria.

Grava ``RagTrilhaConsulta`` e ``RagChunkSelecionado`` a partir do resultado de
``recuperar_contexto_agente()``, vinculando a recuperação ao turno de sessão.

Falhas no registro nunca quebram a recuperação RAG (try/except com log).
"""

from __future__ import annotations

import logging
from typing import Any

from rag.models import RagChunk, RagChunkSelecionado, RagTrilhaConsulta
from rag.services.auditoria_rag import redigir_consulta

logger = logging.getLogger(__name__)

#: Número máximo de chunks a gravar por trilha (evita writes excessivos).
MAX_CHUNKS_POR_TRILHA = 20


def _match_chunk_por_chroma_id(chunks_db, chroma_id: str) -> RagChunk | None:
    """Busca um ``RagChunk`` pelo ``chroma_id`` nos chunks já carregados."""
    for chunk in chunks_db:
        if chunk.chroma_id == chroma_id:
            return chunk
    return None


def _carregar_chunks_db(chromas_ids: list[str]) -> list[RagChunk]:
    """Carrega ``RagChunk`` do banco por lista de ``chroma_id``."""
    if not chromas_ids:
        return []
    return list(RagChunk.objects.filter(chroma_id__in=chromas_ids))


def registrar_trilha_rag(
    *,
    sessao,
    turno: int,
    consulta: str,
    resultado: dict[str, Any],
    decisao_politica: dict[str, Any],
    chunks_recuperados: list[dict[str, Any]],
    tenant_id: str,
    department_id: str,
) -> RagTrilhaConsulta | None:
    """Grava a trilha de auditoria de uma recuperação RAG.

    Args:
        sessao: instância de ``agente_runtime.AgentSession``.
        turno: número do turno da sessão.
        consulta: consulta original do usuário (será redigida).
        resultado: dict retornado por ``recuperar_contexto_agente()``.
        decisao_politica: dicionário com a decisão (modo, camadas, threshold, etc.).
        chunks_recuperados: lista de dicts com ``chroma_id``, ``score``, etc.
        tenant_id: UUID do tenant (isolamento multi-tenant).
        department_id: UUID do departamento.

    Returns:
        A ``RagTrilhaConsulta`` criada, ou ``None`` em caso de falha (não quebra
        o ciclo RAG).
    """
    try:
        from multi_tenant.models import Department, Tenant

        tenant = Tenant.objects.get(id=tenant_id)
        department = Department.objects.get(id=department_id)

        duracao_ms = int(resultado.get("etapas", {}).get("duracao_ms", 0))
        fontes = resultado.get("fontes", []) or []

        trilha = RagTrilhaConsulta.objects.create(
            sessao=sessao,
            turno=turno,
            tenant=tenant,
            department=department,
            consulta_redigida=redigir_consulta(consulta),
            modo=decisao_politica.get("modo", "hibrido"),
            camadas=decisao_politica.get("camadas", []),
            top_k_solicitado=decisao_politica.get("top_k_solicitado", 20),
            top_k_retornado=decisao_politica.get("top_k_retornado", len(chunks_recuperados)),
            similaridade_minima=decisao_politica.get("similaridade_minima", 0.500),
            mmr_habilitado=decisao_politica.get("mmr_habilitado", False),
            mmr_lambda=decisao_politica.get("mmr_lambda"),
            decisao_politica=decisao_politica,
            duracao_ms=duracao_ms,
            resultados_count=decisao_politica.get("resultados_count", len(fontes)),
            status="ok",
        )

        # Grava chunks selecionados (match por chroma_id).
        chromas_ids = [c.get("chroma_id", "") for c in chunks_recuperados if c.get("chroma_id")]
        chunks_db = _carregar_chunks_db(chromas_ids)

        for posicao, chunk_dict in enumerate(chunks_recuperados[:MAX_CHUNKS_POR_TRILHA], start=1):
            chroma_id = chunk_dict.get("chroma_id", "")
            chunk_obj = _match_chunk_por_chroma_id(chunks_db, chroma_id)

            if not chunk_obj:
                # Chunk não encontrado no índice local (ex.: veio do grafo): ignora.
                logger.debug(
                    "Chunk %s não encontrado em RagChunk, pulando seleção",
                    chroma_id,
                )
                continue

            score = chunk_dict.get("score", 0.0)
            threshold = float(decisao_politica.get("similaridade_minima", 0.500))

            criterio = "hibrido"
            if decisao_politica.get("mmr_habilitado"):
                criterio = "mmr"
            elif decisao_politica.get("modo") == "grafo":
                criterio = "grafo"
            elif decisao_politica.get("modo") == "vetor":
                criterio = "top_k"

            RagChunkSelecionado.objects.create(
                trilha=trilha,
                chunk=chunk_obj,
                posicao_ranking=posicao,
                score_similaridade=score,
                passou_threshold=bool("score" not in chunk_dict or score >= threshold),
                criterio_selecao=criterio,
                usado_no_contexto=True,  # O contexto foi montado com estes chunks
                justificativa_chunk=(
                    f"Selecionado por {criterio} na posição {posicao} "
                    f"(score={score:.4f}, threshold={threshold:.3f})"
                ),
            )

        logger.info(
            "Trilha RAG registrada sessao=%s turno=%d trilha_id=%d chunks=%d",
            str(sessao.id)[:8],
            turno,
            trilha.id,
            trilha.chunks_selecionados.count(),
        )
        return trilha

    except Exception as exc:  # noqa: BLE001 — nunca quebra o ciclo RAG
        logger.warning("Falha ao registrar trilha RAG: %s", exc)
        return None
