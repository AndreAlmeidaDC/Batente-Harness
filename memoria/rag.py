# TRACE: 008-alta-coesao-baixo-acoplamento | Serviço de RAG do agente (Agentic RAG). | sha256:2770a2f3
"""Serviço de RAG do agente (Agentic RAG).

Busca por similaridade lexical nos chunks do departamento do funcionário
e devolve o trecho mais relevante para o contexto. Para semântica
vetorial, o caminho é o app `rag/` (EpochDB, feature 009).
"""

import logging
import time

from memoria.models import RagQueryLog, SemanticDocumentChunk

logger = logging.getLogger(__name__)


class AgenteRag:
    """Executa consultas RAG escopadas por departamento."""

    def __init__(self, limite_chunks=3):
        self.limite_chunks = limite_chunks

    def buscar(self, sessao, consulta):
        """Busca os chunks mais relevantes do departamento da sessão."""
        inicio = time.monotonic()
        departamento_id = sessao.employee.department_id

        chunks = list(
            SemanticDocumentChunk.objects.filter(department_id=departamento_id).order_by("pk")[
                : self.limite_chunks * 5
            ]
        )

        # Pontuação lexical simples por ocorrência dos termos da consulta.
        termos = {t.lower() for t in consulta.split() if len(t) > 3}
        resultados = sorted(
            (
                (self._pontuar(chunk.content, termos), chunk)
                for chunk in chunks
                if self._pontuar(chunk.content, termos) > 0
            ),
            key=lambda par: par[0],
            reverse=True,
        )[: self.limite_chunks]

        duracao_ms = int((time.monotonic() - inicio) * 1000)
        RagQueryLog.objects.create(
            session=sessao,
            query=consulta,
            results_count=len(resultados),
            duration_ms=duracao_ms,
        )
        return [chunk.content for _, chunk in resultados]

    @staticmethod
    def _pontuar(texto, termos):
        baixo = texto.lower()
        return sum(baixo.count(termo) for termo in termos)
