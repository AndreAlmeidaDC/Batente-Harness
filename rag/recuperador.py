# TRACE: 008-alta-coesao-baixo-acoplamento | Recuperacao vetorial top-k por escopo (departamento) e em uniao de camadas. | sha256:7af37372
"""Recuperacao vetorial top-k por escopo (departamento) e em uniao de camadas.

Suporta threshold de similaridade configuravel por tenant para filtrar
resultados de baixa qualidade e re-ranking MMR (Maximal Marginal
Relevance) para diversificar resultados e evitar chunks redundantes.
"""

import logging
import math
import re
from typing import Callable

from rag import config
from rag.backend_vetorial import consultar_vetores, consultar_vetores_escopos

logger = logging.getLogger(__name__)


def _palavras(texto: str) -> set[str]:
    """Extrai conjunto de palavras normalizadas de um texto."""
    return set(re.findall(r"\w+", texto.lower()))


def _similaridade_texto(t1: str, t2: str) -> float:
    """Similaridade de Jaccard entre dois textos (sobreposição de palavras)."""
    if not t1 or not t2:
        return 0.0
    p1, p2 = _palavras(t1), _palavras(t2)
    if not p1 or not p2:
        return 0.0
    intersecao = len(p1 & p2)
    uniao = len(p1 | p2)
    return intersecao / uniao if uniao > 0 else 0.0


def mmr_rerank(
    itens: list[dict],
    *,
    consulta_texto: str | None = None,
    lambda_param: float = 0.5,
    top_k: int = 8,
) -> list[dict]:
    """Re-ranking com Maximal Marginal Relevance (MMR).

    MMR equilibra relevância para a consulta com diversidade entre os
    itens selecionados, evitando chunks redundantes que dizem a mesma
    coisa. Como o EpochDB não expõe vetores públicos comparáveis, a
    relevância usa o ``score`` do item (quando disponível) e a
    diversidade usa sobreposição de palavras (Jaccard) entre os textos.

    Args:
        itens: lista de dicts com pelo menos ``score`` (opcional) e
            ``texto``.
        consulta_texto: texto da consulta para calcular similaridade
            textual quando não houver score.
        lambda_param: 0 = só diversidade, 1 = só similaridade (default 0.5).
        top_k: número final de itens retornados.

    Returns:
        Lista re-ordenada com até ``top_k`` itens.
    """
    if not itens:
        return []
    if top_k <= 0:
        return []

    # Candidatas suficientes para diversificar (top_k * 3 ou todos, o que for menor).
    n = min(len(itens), top_k * 3)
    candidatos = list(itens[:n])

    selecionados: list[dict] = []
    restantes = list(candidatos)

    while restantes and len(selecionados) < top_k:
        melhor_idx = -1
        melhor_mmr = -1.0
        for idx, item in enumerate(restantes):
            # Relevância: score do item ou similaridade textual com consulta.
            relevancia = item.get("score", 0.0)
            if consulta_texto and "score" not in item:
                relevancia = _similaridade_texto(consulta_texto, item.get("texto", ""))

            # Diversidade: 1 - máxima similaridade textual com já selecionados.
            diversidade = 1.0
            if selecionados:
                max_sim = 0.0
                for sel in selecionados:
                    sim = _similaridade_texto(item.get("texto", ""), sel.get("texto", ""))
                    max_sim = max(max_sim, sim)
                diversidade = 1.0 - max_sim

            mmr = lambda_param * relevancia + (1.0 - lambda_param) * diversidade
            if mmr > melhor_mmr:
                melhor_mmr = mmr
                melhor_idx = idx

        if melhor_idx >= 0:
            selecionados.append(restantes.pop(melhor_idx))
        else:
            break

    return selecionados


def _obter_config_rag(tenant_id: str):
    """Busca a config RAG do tenant (lazy, sem cache)."""
    try:
        from multi_tenant.models import Tenant
        from rag.models import TenantRagConfig

        tenant = Tenant.objects.filter(id=tenant_id).first()
        if tenant:
            return TenantRagConfig.objects.filter(tenant=tenant).first()
    except Exception:  # noqa: BLE001
        pass
    return None


def _filtrar_por_similaridade(
    itens: list[dict],
    *,
    threshold: float = 0.500,
) -> list[dict]:
    """Remove itens com score abaixo do threshold de similaridade.

    O threshold padrao e 0.500 (50%). Apenas chunks com score >= threshold
    sao retornados ao usuario. Itens **sem** score nao sao cortados: o
    EpochDB ranqueia sem pontuacao publica comparavel e devolve o item
    sem a chave ``score``.
    """
    if threshold <= 0:
        return itens
    filtrados = [item for item in itens if "score" not in item or item["score"] >= threshold]
    removidos = len(itens) - len(filtrados)
    if removidos > 0:
        logger.debug(
            "Filtrados %d chunks com score < %.2f",
            removidos,
            threshold,
        )
    return filtrados


def recuperar_chunks(
    *,
    tenant_id: str,
    department_id: str,
    consulta: str,
    top_k: int = 20,
    threshold: float | None = None,
) -> list[dict]:
    """Recupera os chunks mais relevantes dentro do departamento.

    Args:
        tenant_id: UUID do tenant.
        department_id: UUID do departamento.
        consulta: texto da pergunta.
        top_k: numero de resultados.
        threshold: score minimo de similaridade (None = usar config do tenant).

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source`` e ``score``.
    """
    if threshold is None:
        rag_cfg = _obter_config_rag(tenant_id)
        threshold = float(rag_cfg.similaridade_minima) if rag_cfg else 0.500

    resultados = consultar_vetores(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=consulta,
        top_k=top_k,
    )
    return _filtrar_por_similaridade(resultados, threshold=threshold)


def _camadas_do_agente(agent_template, camadas: list[str]) -> list[dict]:
    """Converte camadas selecionadas do agente em filtros da base vetorial."""
    tenant_id = str(agent_template.department.tenant_id)
    department_id = str(agent_template.department_id)
    agent_template_id = str(agent_template.id)
    resultado = []
    for camada in camadas:
        if camada == "empresa":
            resultado.append({"tipo": "empresa"})
        elif camada == "departamento":
            resultado.append({"tipo": "departamento", "department_id": department_id})
        elif camada == "agente":
            resultado.append(
                {
                    "tipo": "agente",
                    "department_id": department_id,
                    "agent_template_id": agent_template_id,
                }
            )
    return resultado


def recuperar_chunks_agente(
    agent_template,
    consulta: str,
    *,
    top_k: int = 20,
    camadas: list[str] | None = None,
    threshold: float | None = None,
    usar_mmr: bool = True,
) -> list[dict]:
    """Recupera chunks em uniao das camadas autorizadas pelo agente.

    Apenas camadas configuradas em ``rag_camadas`` entram na busca:
    departamento e empresa sao conhecimento compartilhado e exigem
    autorizacao explicita; sem configuracao a busca nao consulta nada
    compartilhado (empresa desabilitada por padrao).

    O isolamento e garantido por tenant: todas as camadas levam o
    ``tenant_id`` do agente.

    Após a busca em cada camada, aplica re-ranking MMR para diversificar
    os resultados e evitar chunks redundantes.

    Args:
        agent_template: instancia de `agente_runtime.AgentTemplate`.
        consulta: texto da pergunta.
        top_k: numero de resultados da uniao.
        camadas: camadas a consultar (padrao: ``rag_camadas`` do agente;
            sem configuracao nenhuma camada compartilhada e consultada —
            empresa e departamento exigem autorizacao explicita, T022).
        threshold: score minimo de similaridade (None = usar config do tenant).
        usar_mmr: aplicar re-ranking MMR para diversificar resultados.

    Returns:
        Lista de dicts com ``chroma_id``, ``texto``, ``source``, ``escopo``
        e ``score``.
    """
    if not consulta.strip():
        return []

    tenant_id = str(agent_template.department.tenant_id)

    if threshold is None:
        rag_cfg = _obter_config_rag(tenant_id)
        threshold = float(rag_cfg.similaridade_minima) if rag_cfg else 0.500

    if camadas is None:
        camadas = list(agent_template.rag_camadas or ())

    filtros = _camadas_do_agente(agent_template, camadas)
    if not filtros:
        return []

    # Top-k distribuído por camada quando houver múltiplas camadas.
    top_k_por_camada = max(1, top_k // max(len(filtros), 1))
    resultados = consultar_vetores_escopos(
        tenant_id=tenant_id,
        consulta=consulta,
        top_k=top_k_por_camada,
        camadas=filtros,
    )
    resultados = _filtrar_por_similaridade(resultados, threshold=threshold)

    if usar_mmr and config.MMR_HABILITADO and resultados:
        resultados = mmr_rerank(
            resultados,
            consulta_texto=consulta,
            lambda_param=config.MMR_LAMBDA,
            top_k=min(config.MMR_TOP_K_FINAL, top_k),
        )

    return resultados
