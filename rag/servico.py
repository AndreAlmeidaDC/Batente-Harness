# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço público do app RAG: recuperação híbrida e debug por etapa. | sha256:5698c44b
"""Serviço público do app RAG: recuperação híbrida e debug por etapa.

Interface `recuperar_contexto` consumível por qualquer componente do
Harness (context-pipeline, agent-runtime, outros modelos). Fallbacks
graciosos: se o EpochDB (vetor ou grafo) estiver indisponível, a
chamada não quebra.
"""

import logging
import time

from django.utils import timezone

from rag import geracao
from rag.models import RagQueryLog
from rag.recuperador import recuperar_chunks, recuperar_chunks_agente
from rag.services.grafo_epochdb import consultar_entidades, consultar_relacoes

logger = logging.getLogger(__name__)


def _obter_escopo(department):
    """Retorna o escopo (tenant_id, department_id) do departamento."""
    return str(department.tenant_id), str(department.id)


def recuperar_contexto_agente(
    agent_template,
    consulta: str,
    *,
    top_k: int = 20,
    incluir_grafo: bool = True,
    max_chars: int = 6000,
    camadas: list[str] | None = None,
    capturar_chunks: bool = False,
) -> dict:
    """Recupera contexto do agente em união de camadas (vetor + grafo).

    A recuperação vetorial percorre as camadas configuradas
    (agente ∪ departamento ∪ empresa); o grafo complementa com o
    conhecimento relacional do departamento do agente.

    Args:
        agent_template: instância de `agente_runtime.AgentTemplate`.
        consulta: pergunta do usuário/modelo.
        top_k: quantidade de chunks vetoriais.
        incluir_grafo: incluir conhecimento relacional do EpochDB (triplas).
        max_chars: limite de caracteres do contexto montado.
        camadas: camadas a consultar (padrão: `rag_camadas` do agente).
        capturar_chunks: se True, inclui a lista completa de chunks
            recuperados na chave ``chunks_completos`` do retorno (usado
            para rastreamento de auditoria).

    Returns:
        Dict com ``contexto``, ``etapas``, ``fontes`` e ``resposta``.
        Quando ``capturar_chunks=True``, inclui também ``chunks_completos``.
    """
    inicio = time.monotonic()
    department = agent_template.department
    tenant_id, department_id = _obter_escopo(department)

    chunks = recuperar_chunks_agente(
        agent_template,
        consulta,
        top_k=top_k,
        camadas=camadas,
    )

    entidades, relacoes = [], []
    modo = "hibrido"
    if incluir_grafo:
        entidades = consultar_entidades(
            tenant_id=tenant_id, department_id=department_id, termo=consulta, limite=10
        )
        relacoes = consultar_relacoes(tenant_id=tenant_id, department_id=department_id, limite=10)
    if not chunks and not entidades:
        modo = "grafo" if entidades or relacoes else "vetor"

    contexto = geracao.montar_contexto(
        chunks=chunks,
        entidades=entidades,
        relacoes=relacoes,
        max_chars=max_chars,
    )

    duracao = int((time.monotonic() - inicio) * 1000)
    _registrar_log(
        department=department,
        consulta=consulta,
        modo=modo,
        results_count=len(chunks) + len(entidades) + len(relacoes),
        duration_ms=duracao,
        origem=f"recuperar_contexto_agente:{agent_template.name}",
    )

    retorno = {
        "contexto": contexto,
        "etapas": {
            "vetor": {"contagem": len(chunks), "amostras": chunks[:3]},
            "grafo": {
                "contagem": len(entidades) + len(relacoes),
                "amostras": (entidades + relacoes)[:3],
            },
            "duracao_ms": duracao,
        },
        "fontes": _montar_fontes(chunks, entidades, relacoes),
        "resposta": "",
    }
    if capturar_chunks:
        retorno["chunks_completos"] = chunks
    return retorno


def recuperar_contexto(
    department,
    consulta: str,
    *,
    top_k: int = 20,
    incluir_grafo: bool = True,
    max_chars: int = 6000,
) -> dict:
    """Recupera contexto híbrido (vetor + grafo) para uma pergunta.

    Args:
        department: instância de `multi_tenant.Department`.
        consulta: pergunta do usuário/modelo.
        top_k: quantidade de chunks vetoriais.
        incluir_grafo: incluir conhecimento relacional do EpochDB.
        max_chars: limite de caracteres do contexto montado.

    Returns:
        Dict com ``contexto``, ``etapas``, ``fontes`` e ``resposta``.
    """
    inicio = time.monotonic()
    tenant_id, department_id = _obter_escopo(department)

    chunks = recuperar_chunks(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=consulta,
        top_k=top_k,
    )

    entidades, relacoes = [], []
    modo = "hibrido"
    if incluir_grafo:
        entidades = consultar_entidades(
            tenant_id=tenant_id, department_id=department_id, termo=consulta, limite=10
        )
        relacoes = consultar_relacoes(tenant_id=tenant_id, department_id=department_id, limite=10)
    if not chunks and not entidades:
        modo = "grafo" if entidades or relacoes else "vetor"

    contexto = geracao.montar_contexto(
        chunks=chunks,
        entidades=entidades,
        relacoes=relacoes,
        max_chars=max_chars,
    )

    duracao = int((time.monotonic() - inicio) * 1000)
    _registrar_log(
        department=department,
        consulta=consulta,
        modo=modo,
        results_count=len(chunks) + len(entidades) + len(relacoes),
        duration_ms=duracao,
        origem="recuperar_contexto",
    )

    return {
        "contexto": contexto,
        "etapas": {
            "vetor": {"contagem": len(chunks), "amostras": chunks[:3]},
            "grafo": {
                "contagem": len(entidades) + len(relacoes),
                "amostras": (entidades + relacoes)[:3],
            },
            "duracao_ms": duracao,
        },
        "fontes": _montar_fontes(chunks, entidades, relacoes),
        "resposta": "",
    }


def responder(
    department,
    consulta: str,
    *,
    top_k: int = 20,
    incluir_grafo: bool = True,
    max_chars: int = 6000,
    max_tokens: int = 1024,
) -> dict:
    """Recupera contexto e gera a resposta final via roteador."""
    tenant_id, _ = _obter_escopo(department)
    resultado = recuperar_contexto(
        department,
        consulta,
        top_k=top_k,
        incluir_grafo=incluir_grafo,
        max_chars=max_chars,
    )
    geracao_resp = geracao.gerar_resposta(
        tenant_id=tenant_id,
        consulta=consulta,
        contexto=resultado["contexto"],
        max_tokens=max_tokens,
    )
    resultado["resposta"] = geracao_resp["resposta"]
    return resultado


def debug_pipeline(department, consulta: str, *, top_k: int = 10) -> dict:
    """Executa o pipeline etapa a etapa para validar a qualidade.

    Critério de pronto: análise por debug de cada etapa (contagens,
    amostras, tempos) e qualidade da resposta.
    """
    tenant_id, department_id = _obter_escopo(department)
    etapas = {}

    inicio = time.monotonic()
    etapas["recuperacao_vetor"] = recuperar_chunks(
        tenant_id=tenant_id,
        department_id=department_id,
        consulta=consulta,
        top_k=top_k,
    )
    etapas["tempo_vetor_ms"] = int((time.monotonic() - inicio) * 1000)

    inicio = time.monotonic()
    etapas["entidades"] = consultar_entidades(
        tenant_id=tenant_id, department_id=department_id, termo=consulta, limite=10
    )
    etapas["relacoes"] = consultar_relacoes(
        tenant_id=tenant_id, department_id=department_id, limite=10
    )
    etapas["tempo_grafo_ms"] = int((time.monotonic() - inicio) * 1000)

    inicio = time.monotonic()
    etapas["contexto"] = geracao.montar_contexto(
        chunks=etapas["recuperacao_vetor"],
        entidades=etapas["entidades"],
        relacoes=etapas["relacoes"],
    )
    etapas["tempo_contexto_ms"] = int((time.monotonic() - inicio) * 1000)

    inicio = time.monotonic()
    resp = geracao.gerar_resposta(
        tenant_id=tenant_id, consulta=consulta, contexto=etapas["contexto"]
    )
    etapas["resposta"] = resp["resposta"]
    etapas["tempo_resposta_ms"] = int((time.monotonic() - inicio) * 1000)

    return {
        "consulta": consulta,
        "etapas": etapas,
        "contagens": {
            "chunks": len(etapas["recuperacao_vetor"]),
            "entidades": len(etapas["entidades"]),
            "relacoes": len(etapas["relacoes"]),
            "chars_contexto": len(etapas["contexto"]),
        },
    }


def _montar_fontes(chunks, entidades, relacoes) -> list[dict]:
    """Converte resultados em lista de fontes citáveis com origem detalhada."""
    fontes = []
    for c in chunks[:8]:
        fonte = c.get("documento") or c.get("source") or "sem referência"
        rotulo = fonte
        if c.get("pagina"):
            rotulo = f"{fonte} (p. {c['pagina']})"
        elif c.get("secao"):
            rotulo = f"{fonte} (seção {c['secao']})"
        fontes.append(
            {
                "tipo": "chunk",
                "documento": fonte,
                "rotulo": rotulo,
                "origem": c.get("source", ""),
                "pagina": c.get("pagina"),
                "secao": c.get("secao"),
                "trecho_inicio": c.get("trecho_inicio"),
                "trecho_fim": c.get("trecho_fim"),
                "score": c.get("score"),
                "texto_previo": (c.get("texto", "") or "")[:200],
            }
        )
    for e in entidades[:5]:
        fontes.append({"tipo": "entidade", "nome": e.get("nome"), "relacao": ""})
    for r in relacoes[:5]:
        fontes.append(
            {
                "tipo": "relacao",
                "nome": r.get("origem"),
                "relacao": f"{r.get('tipo')} -> {r.get('destino')}",
            }
        )
    return fontes


def _registrar_log(*, department, consulta, modo, results_count, duration_ms, origem) -> None:
    """Grava RagQueryLog para auditoria."""
    try:
        RagQueryLog.objects.create(
            department=department,
            query=consulta,
            modo=modo,
            results_count=results_count,
            duration_ms=duration_ms,
            origem=origem,
            created_at=timezone.now(),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Falha ao gravar RagQueryLog: %s", exc)
